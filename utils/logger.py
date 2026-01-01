"""
日志系统模块
配置应用日志记录
"""
import os
import sys
import logging
from logging.handlers import RotatingFileHandler
from config import LOG_DIR


class FilterVerboseLogs(logging.Filter):
    """自定义日志过滤器，过滤掉不需要的日志"""
    
    def filter(self, record):
        message = record.getMessage()
        # 过滤掉 PING/PONG 保活消息
        if 'PING' in message or 'PONG' in message:
            return False
        # 过滤掉 Sending/Received packet 消息
        if 'Sending packet' in message or 'Received packet' in message:
            return False
        # 过滤掉 emitting event 和 received event 消息
        if 'emitting event' in message or 'received event' in message:
            return False
        return True


def setup_logging():
    """配置完整的日志系统"""
    # 日志文件路径
    log_file = os.path.join(LOG_DIR, 'chatroom.log')
    
    # 配置日志格式
    log_format = logging.Formatter(
        '%(asctime)s [%(levelname)s] %(name)s: %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # 配置根日志记录器
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    
    # 清除现有的处理器（避免重复）
    root_logger.handlers.clear()
    
    # 创建过滤器
    verbose_filter = FilterVerboseLogs()
    
    # 文件处理器（轮转日志，最大10MB，保留5个备份）
    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=10*1024*1024,  # 10MB
        backupCount=5,
        encoding='utf-8'
    )
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(log_format)
    file_handler.addFilter(verbose_filter)
    root_logger.addHandler(file_handler)
    
    # 控制台处理器
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(log_format)
    console_handler.addFilter(verbose_filter)
    root_logger.addHandler(console_handler)
    
    # 配置Flask日志
    flask_logger = logging.getLogger('flask.app')
    flask_logger.setLevel(logging.INFO)
    flask_logger.propagate = False  # 不传播到根logger，避免重复
    flask_logger.addHandler(file_handler)
    flask_logger.addHandler(console_handler)
    
    # 禁用 SocketIO 和 EngineIO 的详细日志
    logging.getLogger('socketio').setLevel(logging.ERROR)
    logging.getLogger('engineio').setLevel(logging.ERROR)
    logging.getLogger('socketio.server').setLevel(logging.ERROR)
    logging.getLogger('engineio.server').setLevel(logging.ERROR)
    
    # 禁用 gevent 的 websocket handler 日志（太冗余）
    logging.getLogger('geventwebsocket.handler').setLevel(logging.WARNING)
    
    logging.info("=" * 60)
    logging.info("日志系统已启动")
    logging.info(f"日志文件: {log_file}")
    logging.info("=" * 60)
    
    return log_file
