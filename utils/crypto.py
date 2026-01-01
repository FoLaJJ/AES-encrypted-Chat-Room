"""
加密工具模块
提供密钥派生、盐值管理等功能
"""
import os
import secrets
import hashlib
import logging
from config import SALT_FILE


def get_or_create_salt():
    """获取或创建服务器盐值（持久化）"""
    if os.path.exists(SALT_FILE):
        with open(SALT_FILE, 'r') as f:
            salt = f.read().strip()
            logging.info(f"已加载现有盐值: {SALT_FILE}")
            return salt
    else:
        # 生成新的随机盐值（64字节）
        new_salt = secrets.token_hex(32)
        with open(SALT_FILE, 'w') as f:
            f.write(new_salt)
        logging.info(f"已生成新的盐值并保存到: {SALT_FILE}")
        return new_salt


def derive_encryption_key(password, salt):
    """
    使用 PBKDF2 从密码和盐派生加密密钥
    
    参数:
        password: 房间密码
        salt: 随机盐值
    
    返回:
        派生的加密密钥（hex格式）
    """
    # 使用 PBKDF2-HMAC-SHA256，迭代 100000 次
    key = hashlib.pbkdf2_hmac(
        'sha256',
        password.encode('utf-8'),
        salt.encode('utf-8'),
        100000,  # 迭代次数
        dklen=32  # 密钥长度（256位）
    )
    return key.hex()
