"""
认证路由模块
处理登录、登出等认证相关路由
"""
import hashlib
import html
import logging
import secrets
import time
from flask import render_template, request, jsonify, session, redirect, url_for
from config import ROOM_PASSWORD, BLOCK_DURATION, get_js_files
from utils.auth import (
    check_user_ip_blocked, 
    check_ip_blocked, 
    record_login_success, 
    record_login_failure
)
from routes.api import SERVER_SALT, SERVER_START_TIME

# 存储登录挑战（challenge）
login_challenges = {}
# 上次清理时间
last_challenge_cleanup = 0


def register_auth_routes(app):
    """注册认证路由"""
    
    @app.route('/api/login_challenge', methods=['POST'])
    def get_login_challenge():
        """获取登录挑战（用于防止重放攻击）"""
        global last_challenge_cleanup
        
        data = request.get_json()
        username = data.get('username', '').strip()
        
        if not username or len(username) > 50:
            return jsonify({'success': False, 'message': '用户名无效'})
        
        # 生成随机挑战
        challenge = secrets.token_hex(32)
        current_time = time.time()
        
        # 存储挑战（5分钟有效）
        login_challenges[username] = {
            'challenge': challenge,
            'timestamp': current_time
        }
        
        # 每60秒清理一次过期的挑战（避免每次请求都清理）
        if current_time - last_challenge_cleanup > 60:
            expired = [k for k, v in login_challenges.items() if current_time - v['timestamp'] > 300]
            for k in expired:
                del login_challenges[k]
            last_challenge_cleanup = current_time
        
        return jsonify({
            'success': True,
            'challenge': challenge
        })
    
    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if request.method == 'POST':
            # 获取客户端IP
            client_ip = request.headers.get('X-Forwarded-For', request.remote_addr)
            if ',' in client_ip:
                client_ip = client_ip.split(',')[0].strip()
            
            data = request.get_json()
            response_hash = data.get('response', '')  # 客户端计算的响应
            username = data.get('username', '').strip()
            
            # 验证用户名长度和内容
            if not username or len(username) > 50:
                logging.warning(f"登录失败 - 用户名无效: {username} from {client_ip}")
                return jsonify({'success': False, 'message': '用户名无效（1-50字符）'})
            
            # 转义用户名中的HTML特殊字符
            username = html.escape(username)
            
            # ========== 检查1：用户名+IP组合是否被封禁 ==========
            is_blocked, remaining_time = check_user_ip_blocked(username, client_ip)
            if is_blocked:
                logging.warning(f"登录被阻止（用户名+IP） - 用户: {username}, IP: {client_ip}, 剩余封锁: {remaining_time}分钟")
                return jsonify({
                    'success': False, 
                    'message': f'该用户名登录失败次数过多，请在 {remaining_time} 分钟后重试'
                }), 429
            
            # ========== 检查2：IP全局是否被封禁 ==========
            is_blocked, remaining_time = check_ip_blocked(client_ip)
            if is_blocked:
                logging.warning(f"登录被阻止（IP全局） - IP: {client_ip}, 剩余封锁: {remaining_time}分钟")
                return jsonify({
                    'success': False, 
                    'message': f'该IP登录失败次数过多，请在 {remaining_time} 分钟后重试'
                }), 429
            
            # ========== 验证挑战响应 ==========
            # 获取存储的挑战
            stored = login_challenges.get(username)
            if not stored:
                return jsonify({'success': False, 'message': '请先获取登录挑战'})
            
            challenge = stored['challenge']
            
            # 检查挑战是否过期（5分钟）
            if time.time() - stored['timestamp'] > 300:
                del login_challenges[username]
                return jsonify({'success': False, 'message': '登录挑战已过期，请重试'})
            
            # 删除已使用的挑战（防止重放）
            del login_challenges[username]
            
            # 计算期望的响应：SHA256(SHA256(password) + challenge)
            password_hash = hashlib.sha256(ROOM_PASSWORD.encode('utf-8')).hexdigest()
            expected_response = hashlib.sha256((password_hash + challenge).encode('utf-8')).hexdigest()
            
            if response_hash == expected_response and username:
                # 登录成功
                record_login_success(username, client_ip)
                
                # 获取 User-Agent
                user_agent = request.headers.get('User-Agent', '')
                
                session['authenticated'] = True
                session['username'] = username
                session['password_hash'] = password_hash  # 保存密码哈希用于验证
                session['client_ip'] = client_ip          # 绑定 IP（防止 Session 劫持）
                session['user_agent'] = user_agent        # 绑定 User-Agent
                session.permanent = True
                
                logging.info(f"登录成功 - 用户: {username}, IP: {client_ip}")
                
                # 生成盐值版本号（盐值哈希 + 启动时间戳）
                salt_hash = hashlib.md5(SERVER_SALT.encode()).hexdigest()[:8]
                salt_version = f"{salt_hash}_{SERVER_START_TIME}"
                
                # 返回盐值给前端，让前端使用密码+盐派生密钥
                return jsonify({
                    'success': True,
                    'salt': SERVER_SALT,  # 返回盐值而不是密钥
                    'salt_version': salt_version
                })
            else:
                # ========== 登录失败，记录失败次数 ==========
                should_block_user, should_block_ip, user_attempts_left, ip_total_attempts = record_login_failure(username, client_ip)
                
                logging.warning(f"登录失败 - 用户: {username}, IP: {client_ip}, 该用户剩余尝试: {user_attempts_left}, IP总失败: {ip_total_attempts}")
                
                # 检查是否需要封禁
                if should_block_user:
                    logging.warning(f"用户名+IP已封禁 - 用户: {username}, IP: {client_ip}, 封锁时长: {BLOCK_DURATION}秒")
                    return jsonify({
                        'success': False, 
                        'message': f'该用户名登录失败次数过多，已被封锁 {BLOCK_DURATION//60} 分钟'
                    }), 429
                
                if should_block_ip:
                    logging.warning(f"IP全局已封禁 - IP: {client_ip}, 总失败: {ip_total_attempts}, 封锁时长: {BLOCK_DURATION}秒")
                    return jsonify({
                        'success': False, 
                        'message': f'该IP登录失败次数过多，已被封锁 {BLOCK_DURATION//60} 分钟'
                    }), 429
                
                # 返回友好的错误提示
                return jsonify({
                    'success': False, 
                    'message': f'密码错误，该用户名剩余尝试次数: {user_attempts_left}'
                })
        
        # 如果已登录，直接跳转到聊天室
        if 'authenticated' in session:
            return redirect(url_for('index'))
        
        js_config = get_js_files()
        return render_template('login.html', js=js_config)
    
    @app.route('/logout')
    def logout():
        # 清除会话和加密密钥
        username = session.get('username', 'Unknown')
        session.clear()
        logging.info(f"用户登出: {username}")
        return redirect(url_for('login'))
