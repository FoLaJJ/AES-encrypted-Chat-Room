"""
API 路由模块
处理 API 请求
"""
import hashlib
import logging
from datetime import datetime
from flask import jsonify, request, session
from config import ADMIN_PASSWORD
from utils.database import get_history_messages, clear_all_messages, get_encrypted_image
from utils.scheduler import schedule_config, scheduler, SCHEDULE_JOB_ID, save_schedule_config, configure_schedule_job
from utils.crypto import get_or_create_salt


# 服务器启动时间戳（用于检测服务器重启）
SERVER_START_TIME = datetime.now().strftime('%Y%m%d%H%M%S%f')

# 服务器端盐值（用于密钥派生）
SERVER_SALT = get_or_create_salt()


def register_api_routes(app, socketio):
    """注册 API 路由"""
    
    @app.route('/api/get_key')
    def get_encryption_key():
        # 路由守卫已经处理了未登录和密码更改的情况
        # 返回盐值给前端用于密钥派生
        username = session.get('username', '')
        logging.info(f"用户获取盐值: {username}")
        
        # 生成盐值版本号（盐值哈希 + 启动时间戳）
        salt_hash = hashlib.md5(SERVER_SALT.encode()).hexdigest()[:8]
        salt_version = f"{salt_hash}_{SERVER_START_TIME}"
        
        logging.info(f"返回盐值（前8位）: {SERVER_SALT[:8]}, 版本: {salt_version}")
        
        return jsonify({
            'salt': SERVER_SALT,  # 返回盐值而不是密钥
            'salt_version': salt_version,
            'username': username  # 返回当前用户名
        })
    
    @app.route('/api/history')
    def get_history():
        # 路由守卫已经处理了未登录的情况
        messages = get_history_messages(100)
        
        # 处理加密图片：将文件引用替换为实际的加密数据
        for msg in messages:
            if msg['message_type'] == 'image' and msg['content'].startswith('encrypted://'):
                filename = msg['content'].replace('encrypted://', '')
                encrypted_data = get_encrypted_image(filename)
                if encrypted_data:
                    msg['content'] = encrypted_data
                else:
                    msg['content'] = '[图片已丢失]'
                    msg['message_type'] = 'text'
        
        logging.info(f"用户请求历史消息: {session.get('username')}, 返回 {len(messages)} 条")
        return jsonify({'messages': messages})
    
    @app.route('/api/clear', methods=['POST'])
    def clear_messages():
        # 路由守卫已经处理了未登录的情况
        try:
            data = request.get_json()
            if not data:
                logging.warning("清空请求无效：缺少数据")
                return jsonify({'success': False, 'message': '无效的请求'}), 400
            
            admin_password_hash = data.get('admin_password', '')
            
            # 验证管理员密码哈希
            expected_hash = hashlib.sha256(ADMIN_PASSWORD.encode('utf-8')).hexdigest()
            if admin_password_hash != expected_hash:
                logging.warning(f"清空失败：管理员密码错误 - 用户: {session.get('username')}")
                return jsonify({'success': False, 'message': '管理员密码错误'}), 403
            
            # 密码正确，清空数据
            logging.info(f"开始清空聊天记录 - 操作者: {session.get('username')}")
            clear_all_messages()
            
            # 通知所有客户端清空消息
            socketio.emit('clear_messages', namespace='/')
            
            logging.info("聊天记录清空成功")
            return jsonify({'success': True, 'message': '聊天记录已清空'})
        except Exception as e:
            logging.error(f"清空消息失败: {e}", exc_info=True)
            return jsonify({'success': False, 'message': '清空失败，请重试'}), 500
    
    @app.route('/api/schedule/status')
    def get_schedule_status():
        """获取定时清空状态"""
        # 路由守卫已经处理了未登录的情况
        try:
            # 从调度器获取下次运行时间
            if schedule_config['enabled']:
                job = scheduler.get_job(SCHEDULE_JOB_ID)
                if job and job.next_run_time:
                    schedule_config['next_run'] = job.next_run_time.strftime('%Y-%m-%d %H:%M:%S')
                else:
                    schedule_config['next_run'] = None
            
            return jsonify({
                'enabled': schedule_config['enabled'],
                'type': schedule_config['type'],
                'time': schedule_config['time'],
                'datetime': schedule_config['datetime'],
                'next_run': schedule_config['next_run']
            })
        except Exception as e:
            logging.error(f"获取定时清空状态失败: {e}", exc_info=True)
            return jsonify({'error': '获取状态失败'}), 500
    
    @app.route('/api/schedule/config', methods=['POST'])
    def set_schedule_config():
        """设置定时清空配置"""
        # 路由守卫已经处理了未登录的情况
        try:
            data = request.get_json()
            if not data:
                return jsonify({'success': False, 'message': '无效的请求'}), 400
            
            admin_password_hash = data.get('admin_password', '')
            
            # 验证管理员密码哈希
            expected_hash = hashlib.sha256(ADMIN_PASSWORD.encode('utf-8')).hexdigest()
            if admin_password_hash != expected_hash:
                logging.warning(f"设置定时清空失败：管理员密码错误 - 用户: {session.get('username')}")
                return jsonify({'success': False, 'message': '管理员密码错误'}), 403
            
            # 更新配置
            schedule_config['enabled'] = data.get('enabled', False)
            
            if schedule_config['enabled']:
                schedule_config['type'] = data.get('type')
                
                if schedule_config['type'] == 'daily':
                    schedule_config['time'] = data.get('time')
                    schedule_config['datetime'] = None
                elif schedule_config['type'] == 'once':
                    schedule_config['datetime'] = data.get('datetime')
                    schedule_config['time'] = None
            else:
                schedule_config['type'] = None
                schedule_config['time'] = None
                schedule_config['datetime'] = None
                schedule_config['next_run'] = None
            
            # 保存配置
            save_schedule_config()
            
            # 重新配置定时任务
            configure_schedule_job(socketio, clear_all_messages)
            
            logging.info(f"定时清空配置已更新 - 操作者: {session.get('username')}, 配置: {schedule_config}")
            
            return jsonify({'success': True, 'message': '配置已保存'})
        except Exception as e:
            logging.error(f"设置定时清空配置失败: {e}", exc_info=True)
            return jsonify({'success': False, 'message': '保存失败，请重试'}), 500
