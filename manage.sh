#!/bin/bash
# 聊天室管理脚本

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

PID_FILE="chatroom.pid"
LOG_FILE="logs/chatroom.log"  # 使用logs目录下的日志文件
VENV_DIR="venv"
DATA_DIR="data"
UPLOAD_DIR="$DATA_DIR/uploads"
DB_FILE="$DATA_DIR/chatroom.db"
KEY_FILE="$DATA_DIR/server_encryption_key.txt"
JS_DIR="static/js"
JS_BACKUP_DIR="$JS_DIR/backup"

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 打印带颜色的消息
print_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 检查虚拟环境
check_venv() {
    if [ ! -d "$VENV_DIR" ]; then
        print_error "虚拟环境不存在，请先运行: $0 setup"
        exit 1
    fi
}

# 获取进程状态
get_status() {
    if [ -f "$PID_FILE" ]; then
        PID=$(cat "$PID_FILE")
        if ps -p $PID > /dev/null 2>&1; then
            echo "running"
            return 0
        else
            echo "dead"
            return 1
        fi
    else
        echo "stopped"
        return 2
    fi
}

# 安装依赖
setup() {
    print_info "开始安装..."
    
    # 检查Python
    if ! command -v python3 &> /dev/null; then
        print_error "Python3 未安装"
        print_info "请先安装 Python3: sudo apt install python3 python3-pip python3-venv"
        exit 1
    fi
    
    # 检查 python3-venv 是否可用
    print_info "检查 Python 虚拟环境支持..."
    if ! python3 -m venv --help &> /dev/null; then
        print_error "python3-venv 未安装"
        print_info "请运行: sudo apt install python3-venv"
        exit 1
    fi
    
    # 创建虚拟环境
    if [ ! -d "$VENV_DIR" ]; then
        print_info "创建虚拟环境..."
        if ! python3 -m venv "$VENV_DIR"; then
            print_error "创建虚拟环境失败"
            print_info "请确保已安装: sudo apt install python3-venv python3-full"
            exit 1
        fi
        print_success "虚拟环境创建成功"
    else
        print_info "虚拟环境已存在，跳过创建"
    fi
    
    # 检查虚拟环境是否正常
    if [ ! -f "$VENV_DIR/bin/activate" ]; then
        print_error "虚拟环境损坏，请删除后重新创建"
        print_info "运行: rm -rf $VENV_DIR && $0 setup"
        exit 1
    fi
    
    # 激活虚拟环境
    print_info "激活虚拟环境..."
    source "$VENV_DIR/bin/activate"
    
    # 检查是否成功激活
    if [ -z "$VIRTUAL_ENV" ]; then
        print_error "虚拟环境激活失败"
        exit 1
    fi
    print_success "虚拟环境已激活: $VIRTUAL_ENV"
    
    # 升级pip
    print_info "升级pip..."
    if ! pip install --upgrade pip; then
        print_warning "pip 升级失败，继续安装依赖..."
    fi
    
    # 安装依赖
    print_info "安装依赖..."
    if ! pip install -r requirements.txt; then
        print_error "依赖安装失败"
        print_info "请检查 requirements.txt 文件和网络连接"
        exit 1
    fi
    print_success "依赖安装成功"
    
    # 创建必要的目录
    print_info "创建数据目录..."
    mkdir -p "$DATA_DIR"
    mkdir -p "$UPLOAD_DIR"
    mkdir -p "logs"
    
    # 检查 .env 文件
    if [ ! -f ".env" ]; then
        print_warning ".env 文件不存在"
        print_info "请创建 .env 文件并配置必要的环境变量"
        print_info "参考: cp .env.example .env (如果有示例文件)"
    else
        print_success ".env 文件已存在"
    fi
    
    # ========== 前端混淆环境安装 ==========
    echo ""
    print_info "========== 安装前端混淆环境 =========="
    
    # 检查 Node.js
    if ! command -v node &> /dev/null; then
        print_warning "Node.js 未安装，跳过前端代码混淆"
        print_info "如需混淆 JS 代码，请先安装 Node.js:"
        print_info "  Ubuntu/Debian: sudo apt install nodejs npm"
        print_info "  或访问: https://nodejs.org/"
        print_info "安装后运行: $0 obfuscate"
        SKIP_NODE=1
    else
        NODE_VERSION=$(node --version)
        print_success "Node.js 已安装: $NODE_VERSION"
        SKIP_NODE=0
    fi
    
    # 检查 npm
    if [ "$SKIP_NODE" = "0" ] && ! command -v npm &> /dev/null; then
        print_warning "npm 未安装，跳过前端代码混淆"
        print_info "请安装 npm: sudo apt install npm"
        print_info "安装后运行: $0 obfuscate"
        SKIP_NODE=1
    elif [ "$SKIP_NODE" = "0" ]; then
        NPM_VERSION=$(npm --version)
        print_success "npm 已安装: $NPM_VERSION"
    fi
    
    # 安装 javascript-obfuscator 并执行混淆
    if [ "$SKIP_NODE" = "0" ]; then
        # 安装依赖
        if [ ! -d "node_modules/javascript-obfuscator" ]; then
            print_info "安装 javascript-obfuscator..."
            if npm install javascript-obfuscator --save-dev; then
                print_success "javascript-obfuscator 安装成功"
            else
                print_warning "javascript-obfuscator 安装失败"
                SKIP_NODE=1
            fi
        else
            print_success "javascript-obfuscator 已安装"
        fi
        
        # 执行混淆
        if [ "$SKIP_NODE" = "0" ] && [ -f "obfuscate.js" ]; then
            # 检查是否已经混淆过
            if [ -d "$JS_BACKUP_DIR" ] && [ "$(ls -A $JS_BACKUP_DIR 2>/dev/null)" ]; then
                print_info "JS 代码已混淆，跳过"
            else
                print_info "混淆 JavaScript 代码..."
                if node obfuscate.js; then
                    print_success "JavaScript 代码混淆完成"
                    print_info "原始文件已备份到: $JS_BACKUP_DIR"
                else
                    print_warning "JavaScript 混淆失败，但不影响服务运行"
                fi
            fi
        fi
    fi
    
    echo ""
    print_success "========== 安装完成！=========="
    echo ""
    echo "下一步："
    echo "  1. 检查 .env 配置文件（设置密码等）"
    echo "  2. 运行: $0 start 启动服务"
    echo "  3. 运行: $0 status 查看状态"
    echo ""
    if [ "$SKIP_NODE" = "0" ]; then
        print_info "提示: JS 代码已混淆，如需恢复原始代码运行: $0 restore-js"
    fi
    echo ""
}

# 启动服务
start() {
    check_venv
    
    STATUS=$(get_status)
    if [ "$STATUS" = "running" ]; then
        print_warning "服务已在运行中 (PID: $(cat $PID_FILE))"
        return 0
    fi
    
    print_info "启动聊天室服务..."
    
    # 创建logs目录
    mkdir -p "logs"
    
    # 检查虚拟环境激活脚本
    if [ ! -f "$VENV_DIR/bin/activate" ]; then
        print_error "虚拟环境损坏，请重新安装"
        print_info "运行: rm -rf $VENV_DIR && $0 setup"
        exit 1
    fi
    
    # 激活虚拟环境
    source "$VENV_DIR/bin/activate"
    
    # 检查是否成功激活
    if [ -z "$VIRTUAL_ENV" ]; then
        print_error "虚拟环境激活失败"
        exit 1
    fi
    
    # 检查 app.py 是否存在
    if [ ! -f "app.py" ]; then
        print_error "app.py 文件不存在"
        exit 1
    fi
    
    # 检查 .env 文件
    if [ ! -f ".env" ]; then
        print_warning ".env 文件不存在，使用默认配置"
    fi
    
    # 后台启动（程序内部已配置日志，不需要重定向）
    nohup python3 app.py >/dev/null 2>&1 &
    echo $! > "$PID_FILE"
    
    sleep 2
    
    if ps -p $(cat "$PID_FILE") > /dev/null 2>&1; then
        print_success "服务已启动 (PID: $(cat $PID_FILE))"
        print_info "日志文件: $LOG_FILE"
        print_info "查看日志: $0 logs"
        print_info "实时日志: $0 logs -f"
    else
        print_error "启动失败，请查看日志: $LOG_FILE"
        if [ -f "$LOG_FILE" ]; then
            echo ""
            print_info "最后 20 行日志："
            echo "----------------------------------------"
            tail -n 20 "$LOG_FILE"
            echo "----------------------------------------"
        fi
        rm -f "$PID_FILE"
        exit 1
    fi
}

# 停止服务
stop() {
    STATUS=$(get_status)
    
    if [ "$STATUS" = "stopped" ]; then
        print_warning "服务未运行"
        return 0
    fi
    
    if [ "$STATUS" = "dead" ]; then
        print_warning "进程已死亡，清理PID文件"
        rm -f "$PID_FILE"
        return 0
    fi
    
    print_info "停止聊天室服务..."
    PID=$(cat "$PID_FILE")
    
    kill $PID
    sleep 2
    
    # 如果还在运行，强制杀死
    if ps -p $PID > /dev/null 2>&1; then
        print_warning "进程未响应，强制终止..."
        kill -9 $PID
        sleep 1
    fi
    
    rm -f "$PID_FILE"
    print_success "服务已停止"
}

# 重启服务
restart() {
    print_info "重启聊天室服务..."
    stop
    sleep 1
    start
}

# 查看状态
status() {
    STATUS=$(get_status)
    
    echo "========================================"
    echo "  聊天室服务状态"
    echo "========================================"
    
    if [ "$STATUS" = "running" ]; then
        PID=$(cat "$PID_FILE")
        print_success "状态: 运行中"
        echo "PID: $PID"
        echo "内存使用: $(ps -p $PID -o rss= | awk '{printf "%.2f MB", $1/1024}')"
        echo "运行时间: $(ps -p $PID -o etime= | xargs)"
    elif [ "$STATUS" = "dead" ]; then
        print_error "状态: 进程已死亡"
        echo "PID文件存在但进程不存在"
    else
        print_warning "状态: 未运行"
    fi
    
    echo ""
    echo "数据库: $([ -f "$DB_FILE" ] && echo "存在" || echo "不存在")"
    echo "日志文件: $([ -f $LOG_FILE ] && echo "存在" || echo "不存在")"
    echo "虚拟环境: $([ -d $VENV_DIR ] && echo "存在" || echo "不存在")"
    echo "数据目录: $([ -d $DATA_DIR ] && echo "存在" || echo "不存在")"
    echo "========================================"
}

# 查看日志
logs() {
    if [ ! -f "$LOG_FILE" ]; then
        print_error "日志文件不存在"
        exit 1
    fi
    
    if [ "$1" = "-f" ] || [ "$1" = "--follow" ]; then
        tail -f "$LOG_FILE"
    else
        tail -n 50 "$LOG_FILE"
    fi
}

# 清空所有数据
clear_all() {
    echo "========================================"
    echo "  ⚠️  警告：即将清空所有数据"
    echo "========================================"
    echo "这将删除："
    echo "  - 数据库文件 ($DB_FILE)"
    echo "  - 所有图片 ($UPLOAD_DIR/*)"
    echo "  - 加密密钥 ($KEY_FILE)"
    echo "  - 日志文件 (logs/chatroom.log*)"
    echo ""
    echo "这将保留："
    echo "  - 定时清空配置 (data/schedule_config.json)"
    echo ""
    read -p "确认清空？(输入 'yes' 继续): " confirm
    
    if [ "$confirm" != "yes" ]; then
        print_warning "已取消"
        exit 0
    fi
    
    print_info "清空数据..."
    
    # 停止服务
    STATUS=$(get_status)
    if [ "$STATUS" = "running" ]; then
        print_info "停止服务..."
        stop
        sleep 1
    fi
    
    # 删除数据库
    if [ -f "$DB_FILE" ]; then
        rm "$DB_FILE"
        print_success "数据库已删除"
    fi
    
    # 删除图片
    if [ -d "$UPLOAD_DIR" ]; then
        rm -rf "$UPLOAD_DIR"/*
        print_success "图片已删除"
    fi
    
    # 删除加密密钥
    if [ -f "$KEY_FILE" ]; then
        rm "$KEY_FILE"
        print_success "加密密钥已删除"
    fi
    
    # 删除日志文件
    if [ -d "logs" ]; then
        rm -f logs/chatroom.log*
        print_success "日志文件已删除"
    fi
    
    # 注意：不删除 data/schedule_config.json（定时清空配置）
    
    print_success "清空完成！"
    print_info "定时清空配置已保留"
    print_info "运行: $0 start 重新启动服务"
}

# 强制杀死所有相关进程
pkill_all() {
    print_warning "强制终止聊天室相关进程..."
    
    # 只查找当前目录下运行app.py的进程
    PIDS=$(ps aux | grep "[p]ython.*$(pwd)/app.py" | awk '{print $2}')
    
    if [ -z "$PIDS" ]; then
        print_info "没有找到聊天室相关进程"
    else
        echo "找到聊天室进程: $PIDS"
        for PID in $PIDS; do
            kill -9 $PID
            print_success "已终止进程: $PID"
        done
    fi
    
    # 清理PID文件
    if [ -f "$PID_FILE" ]; then
        rm -f "$PID_FILE"
        print_info "已清理PID文件"
    fi
}

# 混淆 JavaScript 文件
obfuscate_js() {
    echo "========================================"
    echo "  🔒 JavaScript 代码混淆"
    echo "========================================"
    
    # 检查 Node.js
    if ! command -v node &> /dev/null; then
        print_error "Node.js 未安装"
        print_info "请先安装 Node.js: sudo apt install nodejs npm"
        exit 1
    fi
    
    # 检查 npm
    if ! command -v npm &> /dev/null; then
        print_error "npm 未安装"
        print_info "请先安装 npm: sudo apt install npm"
        exit 1
    fi
    
    # 检查是否已安装 javascript-obfuscator
    if [ ! -d "node_modules/javascript-obfuscator" ]; then
        print_info "安装 javascript-obfuscator..."
        npm install javascript-obfuscator --save-dev
        if [ $? -ne 0 ]; then
            print_error "安装 javascript-obfuscator 失败"
            exit 1
        fi
        print_success "javascript-obfuscator 安装成功"
    fi
    
    # 检查 obfuscate.js 是否存在
    if [ ! -f "obfuscate.js" ]; then
        print_error "obfuscate.js 文件不存在"
        exit 1
    fi
    
    # 检查是否已经混淆过（备份目录存在且有文件）
    if [ -d "$JS_BACKUP_DIR" ] && [ "$(ls -A $JS_BACKUP_DIR 2>/dev/null)" ]; then
        print_warning "检测到已有备份，JS 文件可能已经混淆过"
        read -p "是否先恢复原始文件再重新混淆？(y/n): " confirm
        if [ "$confirm" = "y" ] || [ "$confirm" = "Y" ]; then
            restore_js_internal
        fi
    fi
    
    print_info "开始混淆 JavaScript 文件..."
    node obfuscate.js
    
    if [ $? -eq 0 ]; then
        echo ""
        print_success "混淆完成！"
        print_info "原始文件已备份到: $JS_BACKUP_DIR"
        print_info "如需恢复原始文件，运行: $0 restore-js"
    else
        print_error "混淆失败"
        exit 1
    fi
}

# 恢复原始 JavaScript 文件（内部函数）
restore_js_internal() {
    if [ ! -d "$JS_BACKUP_DIR" ]; then
        print_error "备份目录不存在，无法恢复"
        return 1
    fi
    
    if [ ! "$(ls -A $JS_BACKUP_DIR 2>/dev/null)" ]; then
        print_error "备份目录为空，无法恢复"
        return 1
    fi
    
    print_info "恢复原始 JavaScript 文件..."
    
    for file in "$JS_BACKUP_DIR"/*.js; do
        if [ -f "$file" ]; then
            filename=$(basename "$file")
            cp "$file" "$JS_DIR/$filename"
            print_success "已恢复: $filename"
        fi
    done
    
    # 删除混淆后的文件和 manifest
    if [ -d "$JS_DIR/dist" ]; then
        rm -rf "$JS_DIR/dist"
        print_info "已删除混淆文件目录: $JS_DIR/dist"
    fi
    
    print_success "恢复完成！"
    return 0
}

# 恢复原始 JavaScript 文件
restore_js() {
    echo "========================================"
    echo "  🔄 恢复原始 JavaScript 文件"
    echo "========================================"
    
    restore_js_internal
    
    if [ $? -eq 0 ]; then
        echo ""
        print_info "备份文件保留在: $JS_BACKUP_DIR"
        print_info "如需重新混淆，运行: $0 obfuscate"
    fi
}

# 数据迁移功能
migrate() {
    echo "========================================"
    echo "  🔄 数据迁移工具"
    echo "========================================"
    echo "此工具将旧的数据文件迁移到新的data目录结构"
    echo ""
    
    MIGRATED=0
    
    # 创建data目录
    if [ ! -d "$DATA_DIR" ]; then
        print_info "创建data目录..."
        mkdir -p "$DATA_DIR"
        mkdir -p "$UPLOAD_DIR"
    fi
    
    # 迁移数据库文件
    if [ -f "chatroom.db" ] && [ ! -f "$DB_FILE" ]; then
        print_info "迁移数据库文件..."
        mv chatroom.db "$DB_FILE"
        print_success "数据库已迁移: chatroom.db -> $DB_FILE"
        MIGRATED=1
    elif [ -f "chatroom.db" ] && [ -f "$DB_FILE" ]; then
        print_warning "数据库文件已存在于data目录，跳过迁移"
        print_info "旧文件位置: chatroom.db"
        print_info "如需替换，请手动删除 $DB_FILE 后重新运行迁移"
    fi
    
    # 迁移加密密钥
    if [ -f "server_encryption_key.txt" ] && [ ! -f "$KEY_FILE" ]; then
        print_info "迁移加密密钥..."
        mv server_encryption_key.txt "$KEY_FILE"
        print_success "加密密钥已迁移: server_encryption_key.txt -> $KEY_FILE"
        MIGRATED=1
    elif [ -f "server_encryption_key.txt" ] && [ -f "$KEY_FILE" ]; then
        print_warning "加密密钥已存在于data目录，跳过迁移"
        print_info "旧文件位置: server_encryption_key.txt"
        print_info "如需替换，请手动删除 $KEY_FILE 后重新运行迁移"
    fi
    
    # 迁移上传的图片
    if [ -d "static/uploads" ] && [ "$(ls -A static/uploads 2>/dev/null)" ]; then
        print_info "迁移上传的图片..."
        mkdir -p "$UPLOAD_DIR"
        
        COUNT=0
        for file in static/uploads/*; do
            if [ -f "$file" ]; then
                filename=$(basename "$file")
                if [ ! -f "$UPLOAD_DIR/$filename" ]; then
                    cp "$file" "$UPLOAD_DIR/"
                    COUNT=$((COUNT + 1))
                fi
            fi
        done
        
        if [ $COUNT -gt 0 ]; then
            print_success "已迁移 $COUNT 个图片文件到 $UPLOAD_DIR"
            MIGRATED=1
            print_info "原文件保留在 static/uploads，可手动删除"
        else
            print_info "没有新的图片需要迁移"
        fi
    fi
    
    echo ""
    if [ $MIGRATED -eq 1 ]; then
        print_success "迁移完成！"
        print_info "请确保 .env 文件中设置了 DATA_DIR=data"
        print_info "然后运行: $0 restart 重启服务"
    else
        print_info "没有需要迁移的文件"
    fi
    echo "========================================"
}

# 检查系统环境
check_env() {
    echo "========================================"
    echo "  🔍 系统环境检查"
    echo "========================================"
    
    # 检查 Python
    if command -v python3 &> /dev/null; then
        PYTHON_VERSION=$(python3 --version 2>&1)
        print_success "Python: $PYTHON_VERSION"
    else
        print_error "Python3: 未安装"
        echo "  安装命令: sudo apt install python3"
    fi
    
    # 检查 pip
    if command -v pip3 &> /dev/null; then
        PIP_VERSION=$(pip3 --version 2>&1 | head -n1)
        print_success "pip: $PIP_VERSION"
    else
        print_error "pip3: 未安装"
        echo "  安装命令: sudo apt install python3-pip"
    fi
    
    # 检查 venv
    if python3 -m venv --help &> /dev/null 2>&1; then
        print_success "python3-venv: 已安装"
    else
        print_error "python3-venv: 未安装"
        echo "  安装命令: sudo apt install python3-venv python3-full"
    fi
    
    # 检查虚拟环境
    if [ -d "$VENV_DIR" ]; then
        if [ -f "$VENV_DIR/bin/activate" ]; then
            print_success "虚拟环境: 存在且正常"
        else
            print_error "虚拟环境: 损坏"
            echo "  修复命令: rm -rf $VENV_DIR && $0 setup"
        fi
    else
        print_warning "虚拟环境: 不存在"
        echo "  创建命令: $0 setup"
    fi
    
    # 检查 .env 文件
    if [ -f ".env" ]; then
        print_success ".env 文件: 存在"
    else
        print_warning ".env 文件: 不存在"
        echo "  需要创建配置文件"
    fi
    
    # 检查 app.py
    if [ -f "app.py" ]; then
        print_success "app.py: 存在"
    else
        print_error "app.py: 不存在"
    fi
    
    # 检查 requirements.txt
    if [ -f "requirements.txt" ]; then
        print_success "requirements.txt: 存在"
    else
        print_error "requirements.txt: 不存在"
    fi
    
    # 检查目录
    echo ""
    echo "目录状态："
    [ -d "$DATA_DIR" ] && print_success "  data/: 存在" || print_warning "  data/: 不存在"
    [ -d "$UPLOAD_DIR" ] && print_success "  data/uploads/: 存在" || print_warning "  data/uploads/: 不存在"
    [ -d "logs" ] && print_success "  logs/: 存在" || print_warning "  logs/: 不存在"
    [ -d "static" ] && print_success "  static/: 存在" || print_error "  static/: 不存在"
    [ -d "templates" ] && print_success "  templates/: 存在" || print_error "  templates/: 不存在"
    
    # 检查服务状态
    echo ""
    STATUS=$(get_status)
    if [ "$STATUS" = "running" ]; then
        print_success "服务状态: 运行中 (PID: $(cat $PID_FILE))"
    elif [ "$STATUS" = "dead" ]; then
        print_error "服务状态: 进程已死亡"
    else
        print_warning "服务状态: 未运行"
    fi
    
    echo "========================================"
    echo ""
    echo "建议："
    if [ ! -d "$VENV_DIR" ]; then
        echo "  1. 运行 '$0 setup' 安装依赖"
    fi
    if [ ! -f ".env" ]; then
        echo "  2. 创建 .env 配置文件"
    fi
    if [ "$STATUS" != "running" ]; then
        echo "  3. 运行 '$0 start' 启动服务"
    fi
    echo ""
}

# 显示帮助
show_help() {
    cat << EOF
聊天室管理脚本

用法: $0 <命令> [选项]

命令:
  check         检查系统环境和依赖
  setup         安装依赖和初始化环境
  start         启动服务
  stop          停止服务
  restart       重启服务
  status        查看服务状态
  logs          查看日志 (最后50行)
  logs -f       实时查看日志
  clear         清空所有数据 (数据库+图片)
  migrate       迁移旧数据到data目录
  pkill         强制终止所有相关进程
  obfuscate     混淆 JavaScript 代码（增加逆向难度）
  restore-js    恢复原始 JavaScript 代码
  help          显示此帮助信息

示例:
  $0 check              # 检查环境
  $0 setup              # 首次安装
  $0 migrate            # 迁移旧数据
  $0 start              # 启动服务
  $0 status             # 查看状态
  $0 logs -f            # 实时查看日志
  $0 restart            # 重启服务
  $0 obfuscate          # 混淆 JS 代码
  $0 restore-js         # 恢复原始 JS
  $0 clear              # 清空数据
  $0 pkill              # 强制终止

EOF
}

# 主逻辑
case "$1" in
    check)
        check_env
        ;;
    setup)
        setup
        ;;
    start)
        start
        ;;
    stop)
        stop
        ;;
    restart)
        restart
        ;;
    status)
        status
        ;;
    logs)
        logs "$2"
        ;;
    clear)
        clear_all
        ;;
    migrate)
        migrate
        ;;
    pkill)
        pkill_all
        ;;
    obfuscate)
        obfuscate_js
        ;;
    restore-js)
        restore_js
        ;;
    help|--help|-h)
        show_help
        ;;
    *)
        print_error "未知命令: $1"
        echo ""
        show_help
        exit 1
        ;;
esac
