#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
加密聊天室主程序（模块化版本）
"""
import sys
import hashlib
import logging
from flask import Flask, session, request, jsonify, redirect, url_for
from flask_socketio import SocketIO

# 导入配置
from config import (
    SECRET_KEY, HOST, PORT, 
    MAX_CONTENT_LENGTH, SESSION_COOKIE_HTTPONLY, 
    SESSION_COOKIE_SAMESITE, SESSION_LIFETIME,
    ROOM_PASSWORD, ADMIN_PASSWORD, DATA_DIR, DB_PATH, UPLOAD_FOLDER
)

# 导入工具模块
from utils.logger import setup_logging
from utils.crypto import get_or_create_salt
from utils.database import init_db, clear_all_messages
from utils.scheduler import (
    load_schedule_config, 
    configure_schedule_job, 
    start_scheduler, 
    shutdown_scheduler,
    schedule_config
)
from utils.sockets import register_socket_events

# 导入路由模块
from routes.main import register_main_routes
from routes.api import register_api_routes
from routes.auth import register_auth_routes


# ========== 初始化日志系统 ==========
LOG_FILE = setup_logging()

# ========== 预计算密码哈希（避免每次请求都计算） ==========
ROOM_PASSWORD_HASH = hashlib.sha256(ROOM_PASSWORD.encode('utf-8')).hexdigest()


# ========== 检测并配置异步库 ==========
def detect_async_mode():
    """检测可用的异步库并返回async_mode"""
    try:
        import gevent
        print("✅ 检测到 gevent 异步库")
        return 'gevent'
    except ImportError:
        try:
            import eventlet
            print("✅ 检测到 eventlet 异步库")
            return 'eventlet'
        except ImportError:
            print("❌ 错误：未安装异步库 (gevent 或 eventlet)")
            print("生产环境需要异步库支持，请运行以下命令安装：")
            print("  pip install gevent gevent-websocket")
            print("或者：")
            print("  pip install eventlet")
            sys.exit(1)


# 检测异步模式
ASYNC_MODE = detect_async_mode()


# ========== 创建 Flask 应用 ==========
app = Flask(__name__)
app.config['SECRET_KEY'] = SECRET_KEY
app.config['MAX_CONTENT_LENGTH'] = MAX_CONTENT_LENGTH

# ========== Cookie 安全配置（HTTP 环境下的最大保护） ==========
app.config['SESSION_COOKIE_HTTPONLY'] = True      # 防止 JavaScript 访问 Cookie（防 XSS）
app.config['SESSION_COOKIE_SAMESITE'] = 'Strict'  # 严格同站策略（防 CSRF）
app.config['SESSION_COOKIE_NAME'] = '__Host-session' if False else 'session'  # HTTPS 时使用 __Host- 前缀
app.config['PERMANENT_SESSION_LIFETIME'] = SESSION_LIFETIME

# 注意：SESSION_COOKIE_SECURE = True 只能在 HTTPS 下使用
# 在 HTTP 环境下设置为 True 会导致 Cookie 无法发送
# app.config['SESSION_COOKIE_SECURE'] = True  # 仅 HTTPS 时启用

# 配置Flask日志
app.logger.setLevel(logging.INFO)
app.logger.propagate = False  # 避免重复日志

# 禁用 SocketIO 详细日志
socketio = SocketIO(
    app,
    async_mode=ASYNC_MODE,
    cors_allowed_origins="*",
    logger=False,           # 禁用logger
    engineio_logger=False   # 禁用engineio_logger
)


# ========== 安全响应头（HTTP 环境下的额外保护） ==========
@app.after_request
def add_security_headers(response):
    """添加安全响应头"""
    # 防止点击劫持
    response.headers['X-Frame-Options'] = 'DENY'
    
    # 防止 MIME 类型嗅探
    response.headers['X-Content-Type-Options'] = 'nosniff'
    
    # XSS 保护（现代浏览器已内置，但仍建议设置）
    response.headers['X-XSS-Protection'] = '1; mode=block'
    
    # 内容安全策略（CSP）- 限制资源加载来源
    # 允许：自身、CDN 上的 socket.io 和 crypto-js
    csp = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' https://cdn.socket.io https://cdnjs.cloudflare.com; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob:; "
        "connect-src 'self' ws: wss: https://cdn.socket.io; "
        "frame-ancestors 'none';"
    )
    response.headers['Content-Security-Policy'] = csp
    
    # 引用策略 - 不发送 Referer 到其他站点
    response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
    
    # 权限策略 - 禁用不需要的浏览器功能
    response.headers['Permissions-Policy'] = 'geolocation=(), microphone=(), camera=()'
    
    # 缓存控制
    if request.endpoint == 'static':
        # 静态资源缓存1天
        response.headers['Cache-Control'] = 'public, max-age=86400'
    else:
        # 敏感页面不缓存
        response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
        response.headers['Pragma'] = 'no-cache'
        response.headers['Expires'] = '0'
    
    return response


# ========== 全局路由守卫 ==========
@app.before_request
def require_login():
    """未授权用户重定向到登录页"""
    # 允许访问的路由（不需要登录）
    allowed_routes = ['login', 'logout', 'get_login_challenge']
    
    # 允许访问CSS/JS/favicon等静态资源
    if request.endpoint == 'static':
        return None
    
    # 如果访问的是允许的路由，直接放行
    if request.endpoint in allowed_routes:
        return None
    
    # 允许访问登录挑战 API
    if request.path == '/api/login_challenge':
        return None
    
    # 检查是否已登录
    if 'authenticated' not in session:
        # 如果是API请求，返回401
        if request.path.startswith('/api/'):
            return jsonify({'error': 'Unauthorized', 'message': '请先登录'}), 401
        # 如果是页面请求，重定向到登录页
        return redirect(url_for('login'))
    
    # ========== Session 安全验证（防止 Session 劫持） ==========
    # 获取当前请求的 IP 和 User-Agent
    client_ip = request.headers.get('X-Forwarded-For', request.remote_addr)
    if ',' in client_ip:
        client_ip = client_ip.split(',')[0].strip()
    user_agent = request.headers.get('User-Agent', '')
    
    # 验证 IP 是否匹配（可选：某些网络环境 IP 会变化）
    session_ip = session.get('client_ip', '')
    if session_ip and session_ip != client_ip:
        logging.warning(f"Session IP 不匹配，可能的 Session 劫持: 用户={session.get('username')}, 原IP={session_ip}, 当前IP={client_ip}")
        session.clear()
        if request.path.startswith('/api/'):
            return jsonify({'error': 'session_invalid', 'message': '会话已失效，请重新登录'}), 401
        return redirect(url_for('login'))
    
    # 验证 User-Agent 是否匹配
    session_ua = session.get('user_agent', '')
    if session_ua and session_ua != user_agent:
        logging.warning(f"Session User-Agent 不匹配，可能的 Session 劫持: 用户={session.get('username')}")
        session.clear()
        if request.path.startswith('/api/'):
            return jsonify({'error': 'session_invalid', 'message': '会话已失效，请重新登录'}), 401
        return redirect(url_for('login'))
    
    # 检查密码是否已更改（对于已登录用户）
    session_password_hash = session.get('password_hash', '')
    
    # 如果 session 中有密码哈希，检查是否匹配（使用预计算的哈希）
    if session_password_hash and session_password_hash != ROOM_PASSWORD_HASH:
        # 密码已更改，清除 session
        logging.warning(f"密码已更改，强制用户重新登录: {session.get('username')}")
        session.clear()
        
        # 如果是API请求，返回401（重要：不要重定向API请求！）
        if request.path.startswith('/api/'):
            return jsonify({'error': 'password_changed', 'message': '聊天室密码已更改，请重新登录'}), 401
        
        # 如果是页面请求，重定向到登录页
        return redirect(url_for('login'))


# ========== 注册路由和事件处理器 ==========
register_main_routes(app)
register_api_routes(app, socketio)
register_auth_routes(app)
register_socket_events(socketio)


# ========== 主程序入口 ==========
if __name__ == '__main__':
    # 初始化数据库
    init_db()
    
    # 加载定时清空配置
    load_schedule_config()
    
    # 启动调度器
    start_scheduler()
    
    # 配置定时任务
    configure_schedule_job(socketio, clear_all_messages)
    
    # 获取服务器盐值
    SERVER_SALT = get_or_create_salt()
    
    # 打印启动信息
    logging.info("=" * 60)
    logging.info("加密聊天室服务器启动")
    logging.info("=" * 60)
    logging.info(f"数据目录: {DATA_DIR}")
    logging.info(f"数据库路径: {DB_PATH}")
    logging.info(f"图片目录: {UPLOAD_FOLDER}")
    logging.info(f"日志文件: {LOG_FILE}")
    logging.info(f"聊天室密码: {ROOM_PASSWORD}")
    logging.info(f"管理员密码: {ADMIN_PASSWORD}")
    logging.info(f"加密方案: 基于密码派生密钥 (PBKDF2-HMAC-SHA256)")
    logging.info(f"服务器盐值: {SERVER_SALT[:16]}... (已保存)")
    logging.info(f"定时清空: {'已启用' if schedule_config['enabled'] else '未启用'}")
    if schedule_config['enabled'] and schedule_config['next_run']:
        logging.info(f"下次清空: {schedule_config['next_run']}")
    logging.info(f"服务器地址: http://{HOST}:{PORT}")
    logging.info(f"异步模式: {ASYNC_MODE}")
    logging.info(f"Debug模式: 已禁用 (生产环境)")
    logging.info("=" * 60)
    logging.info("服务器启动中...")
    logging.info("提示：使用 Ctrl+C 停止服务")
    logging.info("=" * 60)
    
    try:
        # 使用检测到的异步模式，禁用debug模式
        socketio.run(app, host=HOST, port=PORT, debug=False)
    finally:
        # 关闭调度器
        shutdown_scheduler()
