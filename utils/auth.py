"""
认证和登录限制模块
实现双重封禁机制：用户名+IP 和 IP全局
"""
from datetime import datetime, timedelta
from config import MAX_LOGIN_ATTEMPTS, BLOCK_DURATION

# 登录失败记录
# 1. 用户名+IP组合封禁：防止针对特定用户的暴力破解
# 2. IP全局计数：防止同一IP尝试大量不同用户名
login_attempts_by_user_ip = {}  # {(username, ip): {'count': 失败次数, 'blocked_until': 封锁到期时间}}
login_attempts_by_ip = {}  # {ip: {'count': 总失败次数, 'blocked_until': 封锁到期时间}}


def check_user_ip_blocked(username, client_ip):
    """
    检查用户名+IP组合是否被封禁
    
    返回: (is_blocked, remaining_minutes)
    """
    user_ip_key = (username, client_ip)
    current_time = datetime.now()
    
    if user_ip_key in login_attempts_by_user_ip:
        attempt_info = login_attempts_by_user_ip[user_ip_key]
        
        if 'blocked_until' in attempt_info:
            if current_time < attempt_info['blocked_until']:
                remaining_time = int((attempt_info['blocked_until'] - current_time).total_seconds() / 60)
                return True, remaining_time
            else:
                # 封锁期已过，重置记录
                del login_attempts_by_user_ip[user_ip_key]
    
    return False, 0


def check_ip_blocked(client_ip):
    """
    检查IP全局是否被封禁
    
    返回: (is_blocked, remaining_minutes)
    """
    current_time = datetime.now()
    
    if client_ip in login_attempts_by_ip:
        ip_info = login_attempts_by_ip[client_ip]
        
        if 'blocked_until' in ip_info:
            if current_time < ip_info['blocked_until']:
                remaining_time = int((ip_info['blocked_until'] - current_time).total_seconds() / 60)
                return True, remaining_time
            else:
                # 封锁期已过，重置记录
                del login_attempts_by_ip[client_ip]
    
    return False, 0


def record_login_success(username, client_ip):
    """记录登录成功，清除失败记录"""
    user_ip_key = (username, client_ip)
    
    # 清除该用户名+IP的失败记录
    if user_ip_key in login_attempts_by_user_ip:
        del login_attempts_by_user_ip[user_ip_key]
    
    # 减少IP全局计数，奖励成功登录
    if client_ip in login_attempts_by_ip:
        login_attempts_by_ip[client_ip]['count'] = max(0, login_attempts_by_ip[client_ip]['count'] - 2)
        if login_attempts_by_ip[client_ip]['count'] == 0:
            del login_attempts_by_ip[client_ip]


def record_login_failure(username, client_ip):
    """
    记录登录失败
    
    返回: (should_block_user, should_block_ip, user_attempts_left, ip_total_attempts)
    """
    user_ip_key = (username, client_ip)
    current_time = datetime.now()
    
    # 1. 记录用户名+IP组合的失败次数
    if user_ip_key not in login_attempts_by_user_ip:
        login_attempts_by_user_ip[user_ip_key] = {'count': 0}
    
    login_attempts_by_user_ip[user_ip_key]['count'] += 1
    user_attempts_left = MAX_LOGIN_ATTEMPTS - login_attempts_by_user_ip[user_ip_key]['count']
    
    # 2. 记录IP全局失败次数
    if client_ip not in login_attempts_by_ip:
        login_attempts_by_ip[client_ip] = {'count': 0}
    
    login_attempts_by_ip[client_ip]['count'] += 1
    ip_total_attempts = login_attempts_by_ip[client_ip]['count']
    
    # 3. 检查是否需要封禁用户名+IP组合
    should_block_user = False
    if login_attempts_by_user_ip[user_ip_key]['count'] >= MAX_LOGIN_ATTEMPTS:
        login_attempts_by_user_ip[user_ip_key]['blocked_until'] = current_time + timedelta(seconds=BLOCK_DURATION)
        should_block_user = True
    
    # 4. 检查是否需要封禁IP全局（防止尝试大量不同用户名）
    # IP全局限制更宽松：15次失败才封禁
    IP_GLOBAL_LIMIT = MAX_LOGIN_ATTEMPTS * 3
    should_block_ip = False
    if ip_total_attempts >= IP_GLOBAL_LIMIT:
        login_attempts_by_ip[client_ip]['blocked_until'] = current_time + timedelta(seconds=BLOCK_DURATION)
        should_block_ip = True
    
    return should_block_user, should_block_ip, user_attempts_left, ip_total_attempts
