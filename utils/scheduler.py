"""
定时任务模块
处理定时清空功能
"""
import os
import json
import logging
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger
from config import SCHEDULE_CONFIG_FILE

# 定时清空配置
schedule_config = {
    'enabled': False,
    'type': None,  # 'daily' 或 'once'
    'time': None,  # 每天清空的时间 (HH:MM)
    'datetime': None,  # 指定清空的时间 (ISO格式)
    'next_run': None  # 下次运行时间
}

# 创建调度器
scheduler = BackgroundScheduler(timezone='Asia/Shanghai')
SCHEDULE_JOB_ID = 'clear_messages_job'


def load_schedule_config():
    """从文件加载定时清空配置"""
    global schedule_config
    if os.path.exists(SCHEDULE_CONFIG_FILE):
        try:
            with open(SCHEDULE_CONFIG_FILE, 'r') as f:
                loaded_config = json.load(f)
                schedule_config.update(loaded_config)
                logging.info(f"已加载定时清空配置: {schedule_config}")
        except Exception as e:
            logging.error(f"加载定时清空配置失败: {e}")


def save_schedule_config():
    """保存定时清空配置到文件"""
    try:
        with open(SCHEDULE_CONFIG_FILE, 'w') as f:
            json.dump(schedule_config, f, indent=2)
        logging.info(f"已保存定时清空配置: {schedule_config}")
    except Exception as e:
        logging.error(f"保存定时清空配置失败: {e}")


def execute_scheduled_clear(socketio, clear_all_messages_func):
    """执行定时清空任务"""
    try:
        logging.info("🔥 执行定时清空聊天记录")
        clear_all_messages_func()
        
        # 通知所有客户端
        socketio.emit('clear_messages', namespace='/')
        socketio.emit('system_message', {
            'message': '定时清空：所有聊天记录已被自动清空',
            'timestamp': datetime.now().strftime('%H:%M:%S')
        }, namespace='/')
        
        # 如果是一次性清空，禁用定时任务
        if schedule_config['type'] == 'once':
            schedule_config['enabled'] = False
            schedule_config['next_run'] = None
            save_schedule_config()
            # 移除任务
            if scheduler.get_job(SCHEDULE_JOB_ID):
                scheduler.remove_job(SCHEDULE_JOB_ID)
            logging.info("✅ 一次性清空已完成，定时任务已禁用")
        elif schedule_config['type'] == 'daily':
            # 每天定时清空会自动重复执行
            logging.info("✅ 每日定时清空已完成，明天同一时间将再次执行")
            # 更新 next_run
            update_next_run_time()
    except Exception as e:
        logging.error(f"❌ 执行定时清空失败: {e}", exc_info=True)


def update_next_run_time():
    """更新配置中的下次运行时间"""
    job = scheduler.get_job(SCHEDULE_JOB_ID)
    if job and job.next_run_time:
        schedule_config['next_run'] = job.next_run_time.strftime('%Y-%m-%d %H:%M:%S')
        save_schedule_config()


def configure_schedule_job(socketio, clear_all_messages_func):
    """配置定时清空任务"""
    try:
        # 先移除现有任务
        if scheduler.get_job(SCHEDULE_JOB_ID):
            scheduler.remove_job(SCHEDULE_JOB_ID)
            logging.info("已移除旧的定时任务")
        
        if not schedule_config['enabled']:
            logging.info("定时清空未启用")
            return
        
        if schedule_config['type'] == 'daily':
            # 每天定时清空
            time_str = schedule_config['time']  # "HH:MM"
            hour, minute = map(int, time_str.split(':'))
            
            # 使用 CronTrigger 每天在指定时间执行
            trigger = CronTrigger(hour=hour, minute=minute, second=0)
            scheduler.add_job(
                lambda: execute_scheduled_clear(socketio, clear_all_messages_func),
                trigger=trigger,
                id=SCHEDULE_JOB_ID,
                name='每日定时清空',
                replace_existing=True
            )
            
            job = scheduler.get_job(SCHEDULE_JOB_ID)
            if job and job.next_run_time:
                next_run_str = job.next_run_time.strftime('%Y-%m-%d %H:%M:%S')
                schedule_config['next_run'] = next_run_str
                save_schedule_config()
                logging.info(f"✅ 已配置每日定时清空: 每天 {time_str}, 下次运行: {next_run_str}")
            
        elif schedule_config['type'] == 'once':
            # 指定时间清空
            datetime_str = schedule_config['datetime']
            run_time = datetime.fromisoformat(datetime_str.replace('Z', '+00:00'))
            
            # 检查时间是否在未来
            if run_time <= datetime.now():
                logging.warning("指定时间已过，不会执行")
                schedule_config['enabled'] = False
                schedule_config['next_run'] = None
                save_schedule_config()
                return
            
            # 使用 DateTrigger 在指定时间执行一次
            trigger = DateTrigger(run_date=run_time)
            scheduler.add_job(
                lambda: execute_scheduled_clear(socketio, clear_all_messages_func),
                trigger=trigger,
                id=SCHEDULE_JOB_ID,
                name='指定时间清空',
                replace_existing=True
            )
            
            next_run_str = run_time.strftime('%Y-%m-%d %H:%M:%S')
            schedule_config['next_run'] = next_run_str
            save_schedule_config()
            logging.info(f"✅ 已配置指定时间清空: {next_run_str}")
    
    except Exception as e:
        logging.error(f"❌ 配置定时任务失败: {e}", exc_info=True)


def start_scheduler():
    """启动调度器"""
    scheduler.start()
    logging.info("✅ APScheduler 调度器已启动")


def shutdown_scheduler():
    """关闭调度器"""
    scheduler.shutdown()
    logging.info("调度器已关闭")
