"""
WebSocket 事件处理模块
处理 Socket.IO 连接和消息
"""
import hashlib
import logging
from datetime import datetime
from flask import session, request
from utils.database import save_message, save_encrypted_image
from config import ROOM_PASSWORD

# 存储在线用户
online_users = {}

# 预计算密码哈希（避免每次连接都计算）
ROOM_PASSWORD_HASH = hashlib.sha256(ROOM_PASSWORD.encode('utf-8')).hexdigest()


def register_socket_events(socketio):
    """注册 Socket.IO 事件处理器"""
    
    @socketio.on('connect')
    def handle_connect():
        # 严格验证：必须已登录
        if 'authenticated' not in session or 'username' not in session:
            logging.warning(f"未授权的连接尝试 - SID: {request.sid}, IP: {request.remote_addr}")
            return False  # 拒绝连接
        
        # 检查密码是否已更改（使用预计算的哈希）
        session_password_hash = session.get('password_hash', '')
        
        if session_password_hash and session_password_hash != ROOM_PASSWORD_HASH:
            logging.warning(f"WebSocket 连接被拒绝（密码已更改） - 用户: {session.get('username')}, SID: {request.sid}")
            return False  # 拒绝连接
        
        username = session.get('username')
        
        # 检查用户是否已经在线（避免刷新重复提示）
        is_already_online = username in online_users.values()
        
        online_users[request.sid] = username
        socketio.emit('user_list', list(set(online_users.values())), namespace='/')
        
        # 只有新用户加入时才广播系统消息
        if not is_already_online:
            socketio.emit('system_message', {
                'message': f'{username} 加入了聊天室',
                'timestamp': datetime.now().strftime('%H:%M:%S')
            }, namespace='/')
            logging.info(f"用户连接 - 用户: {username}, SID: {request.sid}, IP: {request.remote_addr}")
        else:
            logging.info(f"用户重新连接 - 用户: {username}, SID: {request.sid}")
    
    @socketio.on('disconnect')
    def handle_disconnect():
        if request.sid in online_users:
            username = online_users[request.sid]
            del online_users[request.sid]
            
            # 检查该用户是否还有其他连接（多标签页）
            is_still_online = username in online_users.values()
            
            socketio.emit('user_list', list(set(online_users.values())), namespace='/')
            
            # 只有用户完全离线时才广播系统消息
            if not is_still_online:
                socketio.emit('system_message', {
                    'message': f'{username} 离开了聊天室',
                    'timestamp': datetime.now().strftime('%H:%M:%S')
                }, namespace='/')
                logging.info(f"用户断开 - 用户: {username}, SID: {request.sid}")
            else:
                logging.info(f"用户部分断开 - 用户: {username}, SID: {request.sid} (仍有其他连接)")
    
    @socketio.on('send_message')
    def handle_message(data):
        try:
            username = session.get('username', 'Unknown')
            message_type = data.get('type', 'text')
            timestamp = datetime.now().strftime('%H:%M:%S')
            
            # 获取加密内容（文本和图片都使用同一个字段）
            encrypted_content = data.get('encrypted_content', '')
            
            if not encrypted_content:
                logging.warning(f"空消息 - 用户: {username}")
                return
            
            # 图片消息：保存加密数据到文件，数据库只存引用
            if message_type == 'image':
                file_ref = save_encrypted_image(encrypted_content)
                if not file_ref:
                    logging.error(f"保存加密图片失败 - 用户: {username}")
                    socketio.emit('error', {'message': '图片保存失败'}, to=request.sid)
                    return
                
                # 数据库存储文件引用
                save_message(username, file_ref, message_type, timestamp)
                
                # 广播时发送完整的加密数据（让其他客户端能解密）
                socketio.emit('receive_message', {
                    'username': username,
                    'content': encrypted_content,
                    'type': message_type,
                    'timestamp': timestamp
                }, namespace='/')
                
                logging.info(f"加密图片已转发 - 用户: {username}, 文件: {file_ref}")
            else:
                # 文本消息：直接存储加密内容
                save_message(username, encrypted_content, message_type, timestamp)
                
                socketio.emit('receive_message', {
                    'username': username,
                    'content': encrypted_content,
                    'type': message_type,
                    'timestamp': timestamp
                }, namespace='/')
                
                logging.info(f"加密消息已转发 - 用户: {username}, 长度: {len(encrypted_content)}")
                
        except Exception as e:
            logging.error(f"handle_message 错误 - 用户: {session.get('username', 'Unknown')}, 错误: {e}")
