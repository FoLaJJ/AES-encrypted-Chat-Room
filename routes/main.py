"""
主要路由模块
处理页面渲染和文件访问
"""
import logging
from flask import render_template, session, send_from_directory, jsonify
from config import UPLOAD_FOLDER, get_js_files


def register_main_routes(app):
    """注册主要路由"""
    
    @app.route('/')
    def index():
        # 路由守卫已经处理了未登录的情况，这里直接返回页面
        logging.info(f"用户访问聊天室: {session.get('username')}")
        js_config = get_js_files()
        return render_template('index.html', js=js_config)
    
    @app.route('/uploads/<path:filename>')
    def serve_upload(filename):
        # 显式检查session验证
        if 'authenticated' not in session:
            return jsonify({'error': 'Unauthorized'}), 401
        return send_from_directory(UPLOAD_FOLDER, filename)
