"""
应用配置模块
从环境变量读取配置
"""
import os
import json
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# ========== 基础配置 ==========
SECRET_KEY = os.getenv('SECRET_KEY', 'change_me_secret')
HOST = os.getenv('HOST', '0.0.0.0')
PORT = int(os.getenv('PORT', 10086))

# ========== 安全配置 ==========
ROOM_PASSWORD = os.getenv('ROOM_PASSWORD', 'change_me')
ADMIN_PASSWORD = os.getenv('ADMIN_PASSWORD', 'change_me_admin')
MAX_LOGIN_ATTEMPTS = int(os.getenv('MAX_LOGIN_ATTEMPTS', 5))
BLOCK_DURATION = int(os.getenv('BLOCK_DURATION', 1800))  # 秒

# ========== 会话配置（HTTP 环境下的安全加固） ==========
SESSION_COOKIE_HTTPONLY = True      # 防止 JavaScript 访问 Cookie
SESSION_COOKIE_SAMESITE = 'Strict'  # 严格模式，防止 CSRF
SESSION_LIFETIME = int(os.getenv('SESSION_LIFETIME', 86400))  # 秒

# ========== 文件上传配置 ==========
MAX_CONTENT_LENGTH = int(os.getenv('MAX_CONTENT_LENGTH', 16)) * 1024 * 1024  # MB

# ========== 目录配置 ==========
DATA_DIR = os.getenv('DATA_DIR', 'data')
LOG_DIR = os.getenv('LOG_DIR', 'logs')
UPLOAD_FOLDER = os.path.join(DATA_DIR, 'uploads')

# ========== 文件路径配置 ==========
DB_PATH = os.path.join(DATA_DIR, 'chatroom.db')
SALT_FILE = os.path.join(DATA_DIR, 'server_salt.txt')
SCHEDULE_CONFIG_FILE = os.path.join(DATA_DIR, 'schedule_config.json')

# 创建必要的目录
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ========== JS 混淆配置 ==========
# 使用绝对路径，基于当前文件所在目录
_CONFIG_DIR = os.path.dirname(os.path.abspath(__file__))
JS_MANIFEST_FILE = os.path.join(_CONFIG_DIR, 'static', 'js', 'dist', 'manifest.json')

def get_js_files():
    """获取混淆后的 JS 文件名，如果没有混淆则返回原始文件列表"""
    import logging
    logging.debug(f"检查 manifest 文件: {JS_MANIFEST_FILE}, 存在: {os.path.exists(JS_MANIFEST_FILE)}")
    
    if os.path.exists(JS_MANIFEST_FILE):
        try:
            with open(JS_MANIFEST_FILE, 'r') as f:
                manifest = json.load(f)
            logging.info(f"使用混淆后的 JS 文件: {manifest}")
            return {
                'obfuscated': True,
                'chat_js': f"/static/js/dist/{manifest['chat']}",
                'login_js': f"/static/js/dist/{manifest['login']}"
            }
        except Exception as e:
            logging.error(f"读取 manifest 失败: {e}")
    
    # 未混淆，返回原始文件列表
    logging.info("使用原始 JS 文件")
    return {
        'obfuscated': False,
        'chat_js_files': [
            '/static/js/crypto-utils.js',
            '/static/js/emojis.js',
            '/static/js/chat-core.js',
            '/static/js/chat-ui.js',
            '/static/js/chat-socket.js',
            '/static/js/chat-schedule.js',
            '/static/js/chat-init.js'
        ],
        'login_js': '/static/js/login.js'
    }
