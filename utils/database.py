"""
数据库操作模块
处理消息存储、图片保存等
"""
import os
import sqlite3
import uuid
import logging
from contextlib import contextmanager
from config import DB_PATH, UPLOAD_FOLDER

# 数据库连接配置
DB_TIMEOUT = 30  # 连接超时时间


@contextmanager
def get_db():
    """数据库上下文管理器"""
    conn = sqlite3.connect(DB_PATH, timeout=DB_TIMEOUT)
    conn.execute("PRAGMA encoding = 'UTF-8'")
    conn.execute("PRAGMA journal_mode = WAL")  # 使用 WAL 模式提高并发性能
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def init_db():
    """初始化数据库"""
    with get_db() as conn:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                content TEXT NOT NULL,
                message_type TEXT DEFAULT 'text',
                timestamp TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        # 创建索引以加速查询
        conn.execute('CREATE INDEX IF NOT EXISTS idx_messages_id ON messages(id DESC)')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_messages_type ON messages(message_type)')
        conn.commit()
    logging.info("数据库已初始化")


def save_message(username, content, message_type, timestamp):
    """保存消息到数据库（端到端加密：存储加密内容）"""
    with get_db() as conn:
        conn.execute(
            'INSERT INTO messages (username, content, message_type, timestamp) VALUES (?, ?, ?, ?)',
            (username, content, message_type, timestamp)
        )
        conn.commit()
    logging.info(f"消息已保存 - 用户: {username}, 类型: {message_type}")


def save_encrypted_image(encrypted_data):
    """保存加密图片到文件系统
    
    加密图片以文件形式存储，而不是存在数据库中，
    这样可以避免数据库膨胀，同时保持端到端加密。
    """
    try:
        if not encrypted_data:
            logging.error("encrypted_data为空")
            return None
        
        # 生成唯一文件名（使用 .enc 扩展名表示加密文件）
        image_id = str(uuid.uuid4())
        image_filename = f'{image_id}.enc'
        image_path = os.path.join(UPLOAD_FOLDER, image_filename)
        
        # 直接保存加密数据（不解码，保持加密状态）
        with open(image_path, 'w', encoding='utf-8') as f:
            f.write(encrypted_data)
        
        logging.info(f"加密图片已保存: {image_path} (大小: {len(encrypted_data)} bytes)")
        
        # 返回文件引用（不是URL，因为需要通过API获取）
        return f'encrypted://{image_filename}'
    except Exception as e:
        logging.error(f"保存加密图片失败: {e}", exc_info=True)
        return None


def get_encrypted_image(filename):
    """读取加密图片文件"""
    try:
        image_path = os.path.join(UPLOAD_FOLDER, filename)
        if os.path.exists(image_path):
            with open(image_path, 'r', encoding='utf-8') as f:
                return f.read()
        return None
    except Exception as e:
        logging.error(f"读取加密图片失败: {e}", exc_info=True)
        return None


def get_history_messages(limit=100):
    """获取历史消息（返回加密内容，前端自行解密）"""
    with get_db() as conn:
        cursor = conn.execute(
            'SELECT username, content, message_type, timestamp FROM messages ORDER BY id DESC LIMIT ?',
            (limit,)
        )
        messages = cursor.fetchall()
        result = [dict(msg) for msg in reversed(messages)]
    logging.info(f"加载历史消息: {len(result)} 条")
    return result


def clear_all_messages():
    """清空所有消息"""
    with get_db() as conn:
        try:
            # 获取所有图片消息，删除对应的加密文件
            cursor = conn.execute("SELECT content FROM messages WHERE message_type='image'")
            deleted_count = 0
            for row in cursor:
                content = row[0]
                # 处理加密图片文件引用
                if content.startswith('encrypted://'):
                    filename = content.replace('encrypted://', '')
                    file_path = os.path.join(UPLOAD_FOLDER, filename)
                    
                    if os.path.exists(file_path):
                        try:
                            os.remove(file_path)
                            deleted_count += 1
                            logging.info(f"已删除加密图片: {file_path}")
                        except Exception as e:
                            logging.error(f"删除加密图片失败: {file_path}, 错误: {e}")
            
            # 清空数据库
            conn.execute('DELETE FROM messages')
            conn.commit()
            logging.info(f"数据库已清空，共删除 {deleted_count} 个加密图片文件")
        except Exception as e:
            logging.error(f"清空消息时出错: {e}", exc_info=True)
            raise
