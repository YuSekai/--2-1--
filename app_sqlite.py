from flask import Flask, render_template, request, jsonify, session, send_from_directory
import sqlite3
import uuid
from datetime import datetime
import os
import random

app = Flask(__name__)
app.secret_key = os.urandom(24)

# 数据库文件路径
DB_FILE = 'place_pulse.db'

def get_db_connection():
    """获取数据库连接"""
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def normalize_image_url(url):
    """
    规范化图片URL，统一处理图片路径
    - 外部URL（http/https）: 保持不变
    - 已经是/data/路径: 保持不变（兼容旧数据）
    - 只是文件名: 添加/data/前缀
    - 以/开头的其他路径: 提取文件名并添加/data/前缀
    """
    if not url:
        return url
    
    # 外部URL保持不变
    if url.startswith('http://') or url.startswith('https://'):
        return url
    
    # 已经以/data/开头，保持不变（兼容旧数据）
    if url.startswith('/data/'):
        return url
    
    # 提取文件名（处理各种路径格式）
    if '/' in url:
        # 包含路径分隔符，提取文件名
        filename = url.split('/')[-1]
    else:
        # 直接就是文件名
        filename = url
    
    # 统一格式化为 /data/文件名
    return f'/data/{filename}'

def generate_pair_id(image1_url, image2_url):
    """
    根据两张图片的URL生成唯一的pair_id
    通过排序确保同样的两张图片组合生成相同的pair_id
    格式: pair_filename1_filename2（文件名已排序）
    """
    # 提取文件名（去掉路径）
    img1 = image1_url.split('/')[-1] if '/' in image1_url else image1_url
    img2 = image2_url.split('/')[-1] if '/' in image2_url else image2_url
    
    # 排序后拼接，确保顺序一致性
    sorted_urls = sorted([img1, img2])
    return f"pair_{sorted_urls[0]}_{sorted_urls[1]}"

def parse_pair_id(pair_id):
    """
    从 pair_id 解析出两张图片的文件名
    返回: (image1_filename, image2_filename) 或 None（如果解析失败）
    
    pair_id 格式: pair_filename1_filename2
    由于文件名已排序（sorted），我们通过查找扩展名来确定文件名边界
    """
    if not pair_id or not pair_id.startswith('pair_'):
        return None
    
    # 去掉 'pair_' 前缀
    pair_id_without_prefix = pair_id[5:]
    
    # 查找所有可能的图片扩展名位置
    image_extensions = ['.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp']
    
    # 查找第一个文件名的扩展名位置
    first_ext_pos = -1
    first_ext = None
    for ext in image_extensions:
        pos = pair_id_without_prefix.find(ext)
        if pos > 0:
            first_ext_pos = pos + len(ext)
            first_ext = ext
            break
    
    if first_ext_pos <= 0:
        # 没找到扩展名，尝试简单分割（假设文件名不包含下划线）
        parts = pair_id_without_prefix.split('_', 1)
        if len(parts) == 2:
            return (parts[0], parts[1])
        return None
    
    # 第一个文件名：从开始到扩展名结束
    first_filename = pair_id_without_prefix[:first_ext_pos]
    
    # 第二个文件名：从第一个文件名后的下划线开始
    rest = pair_id_without_prefix[first_ext_pos:]
    if not rest.startswith('_'):
        # 如果没有下划线分隔符，说明格式不对
        return None
    
    second_filename = rest[1:]  # 去掉下划线
    
    # 验证第二个文件名也有扩展名
    has_ext = any(second_filename.endswith(ext) for ext in image_extensions)
    if not has_ext:
        return None
    
    return (first_filename, second_filename)

def init_database():
    """初始化数据库"""
    conn = get_db_connection()
    cursor = conn.cursor()

    # 创建用户表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT UNIQUE NOT NULL,
            age_group TEXT,
            gender TEXT,
            education TEXT,
            city TEXT,
            years_in_city TEXT,
            occupation TEXT,
            income TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # 创建维度表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS dimensions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            dimension_id TEXT UNIQUE NOT NULL,
            label TEXT NOT NULL,
            description TEXT,
            display_order INTEGER DEFAULT 0,
            is_active BOOLEAN DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # 创建图片对表（保持简洁）
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS image_pairs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pair_id TEXT UNIQUE NOT NULL,
            image1_url TEXT NOT NULL,
            image2_url TEXT NOT NULL,
            location1 TEXT,
            location2 TEXT,
            is_active BOOLEAN DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # 创建独立的图片统计表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS image_statistics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            image_url TEXT NOT NULL,
            dimension_id TEXT NOT NULL,
            times_selected INTEGER DEFAULT 0,
            times_shown INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(image_url, dimension_id)
        )
    ''')

    # 创建图片对统计表（记录成对比较的结果）
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS pair_statistics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pair_id TEXT NOT NULL,
            dimension_id TEXT NOT NULL,
            image1_selected INTEGER DEFAULT 0,
            image2_selected INTEGER DEFAULT 0,
            equal_selected INTEGER DEFAULT 0,
            total_comparisons INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(pair_id, dimension_id)
        )
    ''')

    # 创建投票记录表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS votes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT,
            pair_id TEXT NOT NULL,
            dimension_id TEXT NOT NULL,
            choice TEXT NOT NULL CHECK(choice IN ('1', '2', 'equal')),
            session_id TEXT,
            ip_address TEXT,
            user_agent TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # 创建报告表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pair_id TEXT NOT NULL,
            image_number INTEGER NOT NULL,
            reason TEXT,
            session_id TEXT,
            ip_address TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # 插入维度数据
    dimensions = [
        ('unique', 'Which place looks more unique?', '哪个地方看起来更独特？', 1),
        ('safer', 'Which place looks safer?', '哪个地方看起来更安全？', 2),
        ('livelier', 'Which place looks livelier?', '哪个地方看起来更有活力？', 3),
        ('beautiful', 'Which place is more beautiful?', '哪个地方更美丽？', 4),
        ('wealthier', 'Which place looks wealthier?', '哪个地方看起来更富裕？', 5),
        ('boring', 'Which place looks more boring?', '哪个地方看起来更无聊？', 6)
    ]

    cursor.executemany('''
        INSERT OR IGNORE INTO dimensions (dimension_id, label, description, display_order)
        VALUES (?, ?, ?, ?)
    ''', dimensions)

    # 注意：不再插入预定义的图片对数据
    # 现在图片对是动态从 data 文件夹随机选择的，不再依赖 image_pairs 表中的预定义数据
    # image_pairs 表仍然保留用于统计和兼容性，但不再需要预填充数据

    conn.commit()
    conn.close()

def init_session():
    """初始化会话"""
    if 'session_id' not in session:
        session['session_id'] = str(uuid.uuid4())
    return session['session_id']

@app.route('/')
def index():
    """主页"""
    init_session()
    # 默认维度：美丽（beautiful）
    return render_template('index.html', initial_dimension_id='beautiful')

def _resolve_dimension_id(dim_key: str):
    """根据路径参数解析维度ID。
    - 如果是纯数字：按 display_order 匹配（1 -> 排序第1的维度）
    - 否则：按 dimension_id 精确匹配
    找不到则返回 None
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        if dim_key.isdigit():
            cursor.execute('''
                SELECT dimension_id FROM dimensions
                WHERE is_active = 1 AND display_order = ?
            ''', (int(dim_key),))
            row = cursor.fetchone()
            conn.close()
            return row['dimension_id'] if row else None
        else:
            cursor.execute('''
                SELECT dimension_id FROM dimensions
                WHERE is_active = 1 AND dimension_id = ?
            ''', (dim_key,))
            row = cursor.fetchone()
            conn.close()
            return row['dimension_id'] if row else None
    except Exception:
        return None

@app.route('/<dim_key>')
def index_with_dimension(dim_key):
    """支持通过路径选择维度，例如 /1 或 /unique"""
    init_session()
    dim_id = _resolve_dimension_id(str(dim_key)) or ''
    return render_template('index.html', initial_dimension_id=dim_id)

@app.route('/data/<filename>')
def serve_data(filename):
    """提供data文件夹中的图片文件"""
    return send_from_directory('data', filename)

@app.route('/api/dimensions', methods=['GET'])
def get_dimensions():
    """获取所有维度"""
    print("[API] /api/dimensions 被调用")
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT dimension_id, label, description, display_order
            FROM dimensions
            WHERE is_active = 1
            ORDER BY display_order
        ''')
        dimensions = [dict(row) for row in cursor.fetchall()]
        
        print(f"[DEBUG] 从数据库获取到 {len(dimensions)} 个维度")
        
        # 将label字段改为中文（使用description字段）
        for dim in dimensions:
            original_label = dim.get('label', '')
            if dim.get('description'):
                dim['label'] = dim['description']  # 使用中文描述作为显示标签
                print(f"[DEBUG] 维度 {dim['dimension_id']}: '{original_label}' -> '{dim['label']}'")
        
        conn.close()
        print(f"[API] /api/dimensions 返回成功")
        return jsonify({'success': True, 'data': dimensions})
    except Exception as e:
        import traceback
        print(f"[ERROR] /api/dimensions 发生异常: {str(e)}")
        print(traceback.format_exc())
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/image-pair', methods=['GET'])
def get_image_pair():
    """获取图片对 - 直接从data文件夹读取图片文件，随机选择2张组成对，确保每张图片在该维度被选择次数<20"""
    dimension_id = request.args.get('dimension_id', 'unique')
    max_attempts = 100
    
    print(f"[API] /api/image-pair 被调用, dimension_id={dimension_id}")
    
    try:
        # 直接从data文件夹读取所有图片文件
        data_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
        if not os.path.exists(data_dir):
            return jsonify({
                'success': False,
                'error': 'data文件夹不存在',
                'message': f'data文件夹不存在: {data_dir}'
            }), 404
        
        # 获取所有图片文件（支持常见图片格式）
        image_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp'}
        image_files = []
        for filename in os.listdir(data_dir):
            file_path = os.path.join(data_dir, filename)
            if os.path.isfile(file_path):
                _, ext = os.path.splitext(filename.lower())
                if ext in image_extensions:
                    image_files.append(filename)
        
        print(f"[DEBUG] data文件夹路径: {data_dir}")
        print(f"[DEBUG] 找到的图片文件: {image_files}")
        
        if len(image_files) < 2:
            return jsonify({
                'success': False, 
                'error': '图片数量不足',
                'message': f'data文件夹中只有{len(image_files)}张图片，需要至少2张'
            }), 404
        
        # 连接数据库查询投票统计
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # 尝试随机选择一对图片，确保：
        # 两张图片各自在该维度被选择次数 < 20
        for attempt in range(max_attempts):
            # 从文件列表中随机选择2张不同的图片
            img1_filename, img2_filename = random.sample(image_files, 2)
            
            # 规范化图片URL（只使用文件名）
            image1_url = img1_filename
            image2_url = img2_filename
            
            # 生成pair_id
            pair_id = generate_pair_id(image1_url, image2_url)
            
            # 查询图片1在该维度被选择的次数
            cursor.execute("""
                SELECT COUNT(*) as selected_count
                FROM votes
                WHERE dimension_id = ?
                AND (
                    (pair_id LIKE ? AND choice = '1')
                    OR (pair_id LIKE ? AND choice = '2')
                )
            """, (dimension_id, f'pair_{img1_filename}_%', f'pair_%_{img1_filename}'))
            
            img1_selected = cursor.fetchone()[0]
            
            # 查询图片2在该维度被选择的次数
            cursor.execute("""
                SELECT COUNT(*) as selected_count
                FROM votes
                WHERE dimension_id = ?
                AND (
                    (pair_id LIKE ? AND choice = '1')
                    OR (pair_id LIKE ? AND choice = '2')
                )
            """, (dimension_id, f'pair_{img2_filename}_%', f'pair_%_{img2_filename}'))
            
            img2_selected = cursor.fetchone()[0]
            
            # 检查条件：仅限制每张图片被选择次数<20
            if img1_selected < 20 and img2_selected < 20:
                # 查询图片对在当前维度的投票数（仅用于显示）
                cursor.execute("""
                    SELECT COUNT(*) as vote_count
                    FROM votes
                    WHERE pair_id = ? AND dimension_id = ?
                """, (pair_id, dimension_id))
                pair_vote_count = cursor.fetchone()[0]
                
                conn.close()
                return jsonify({
                    'success': True,
                    'data': {
                        'pair_id': pair_id,
                        'image1_url': normalize_image_url(image1_url),
                        'image2_url': normalize_image_url(image2_url),
                        'location1': '',
                        'location2': '',
                        'vote_count': pair_vote_count,
                        'image1_selected': img1_selected,
                        'image2_selected': img2_selected,
                        'image1_needed': 20 - img1_selected,
                        'image2_needed': 20 - img2_selected
                    }
                })
        
        # 如果尝试多次都找不到可用的图片对，返回提示
        print(f"[WARN] 尝试了{max_attempts}次，未找到符合条件的图片对")
        conn.close()
        return jsonify({
            'success': False,
            'error': '暂无可用图片对',
            'message': f'尝试了{max_attempts}次，暂时没有可用的图片对（可能需要更多图片或降低限制）'
        }), 404
        
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        print(f"[ERROR] /api/image-pair 发生异常: {str(e)}")
        print(f"[ERROR] 错误堆栈:\n{error_trace}")
        return jsonify({
            'success': False, 
            'error': str(e),
            'message': f'服务器错误: {str(e)}'
        }), 500

@app.route('/api/vote', methods=['POST'])
def submit_vote():
    """提交投票"""
    try:
        data = request.json
        pair_id = data.get('pair_id')
        dimension_id = data.get('dimension_id')
        choice = data.get('choice')

        if not all([pair_id, dimension_id, choice]):
            return jsonify({'success': False, 'error': '缺少必需字段'}), 400

        if choice not in ['1', '2', 'equal']:
            return jsonify({'success': False, 'error': '无效的选择'}), 400

        session_id = init_session()
        ip_address = request.remote_addr
        user_agent = request.headers.get('User-Agent', '')

        conn = get_db_connection()
        cursor = conn.cursor()

        # 记录投票历史
        cursor.execute('''
            INSERT INTO votes (user_id, pair_id, dimension_id, choice, session_id, ip_address, user_agent)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (session.get('user_id'), pair_id, dimension_id, choice, session_id, ip_address, user_agent))

        # 从 pair_id 解析图片URL
        # pair_id 格式: pair_img1_filename_img2_filename
        # 例如: pair_50e5f7d4d7c3df413b00056a.jpg_50e5f7d4d7c3df413b00056b.jpg
        parsed = parse_pair_id(pair_id)
        if parsed:
            img1_filename, img2_filename = parsed
            image1_url = normalize_image_url(img1_filename)
            image2_url = normalize_image_url(img2_filename)
        else:
            # 如果解析失败，尝试从数据库查询（向后兼容旧数据）
            cursor.execute('SELECT image1_url, image2_url FROM image_pairs WHERE pair_id = ?', (pair_id,))
            pair_info = cursor.fetchone()
            if pair_info:
                image1_url = pair_info['image1_url']
                image2_url = pair_info['image2_url']
            else:
                conn.close()
                return jsonify({'success': False, 'error': '无法解析图片对信息'}), 400

        # 更新单张图片统计
        if choice in ['1', '2']:
            selected_image_url = image1_url if choice == '1' else image2_url

            # 更新选中图片的统计
            cursor.execute('''
                INSERT INTO image_statistics (image_url, dimension_id, times_selected, times_shown, updated_at)
                VALUES (?, ?, 1, 1, CURRENT_TIMESTAMP)
                ON CONFLICT(image_url, dimension_id) DO UPDATE SET
                    times_selected = times_selected + 1,
                    times_shown = times_shown + 1,
                    updated_at = CURRENT_TIMESTAMP
            ''', (selected_image_url, dimension_id))

            # 更新未选中图片的展示次数
            unselected_image_url = image2_url if choice == '1' else image1_url
            cursor.execute('''
                INSERT INTO image_statistics (image_url, dimension_id, times_shown, updated_at)
                VALUES (?, ?, 1, CURRENT_TIMESTAMP)
                ON CONFLICT(image_url, dimension_id) DO UPDATE SET
                    times_shown = times_shown + 1,
                    updated_at = CURRENT_TIMESTAMP
            ''', (unselected_image_url, dimension_id))
        else:  # equal choice
            # 两张图片都增加展示次数，但不增加选择次数
            for image_url in [image1_url, image2_url]:
                cursor.execute('''
                    INSERT INTO image_statistics (image_url, dimension_id, times_shown, updated_at)
                    VALUES (?, 1, CURRENT_TIMESTAMP)
                    ON CONFLICT(image_url, dimension_id) DO UPDATE SET
                        times_shown = times_shown + 1,
                        updated_at = CURRENT_TIMESTAMP
                ''', (image_url, dimension_id))

        # 更新图片对统计
        if choice == '1':
            update_field = 'image1_selected'
        elif choice == '2':
            update_field = 'image2_selected'
        else:
            update_field = 'equal_selected'

        cursor.execute(f'''
            INSERT INTO pair_statistics (pair_id, dimension_id, {update_field}, total_comparisons, updated_at)
            VALUES (?, ?, 1, 1, CURRENT_TIMESTAMP)
            ON CONFLICT(pair_id, dimension_id) DO UPDATE SET
                {update_field} = {update_field} + 1,
                total_comparisons = total_comparisons + 1,
                updated_at = CURRENT_TIMESTAMP
        ''', (pair_id, dimension_id))

        conn.commit()
        conn.close()

        return jsonify({'success': True})

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/report', methods=['POST'])
def report_image():
    """报告不良图片"""
    try:
        data = request.json
        pair_id = data.get('pair_id')
        image_number = data.get('image_number')
        reason = data.get('reason', '')

        if not all([pair_id, image_number]):
            return jsonify({'success': False, 'error': 'Missing required fields'}), 400

        session_id = init_session()
        ip_address = request.remote_addr

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO reports (pair_id, image_number, reason, session_id, ip_address)
            VALUES (?, ?, ?, ?, ?)
        ''', (pair_id, image_number, reason, session_id, ip_address))
        conn.commit()
        conn.close()

        return jsonify({'success': True})

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/statistics', methods=['GET'])
def get_statistics():
    """获取统计信息"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # 总投票数
        cursor.execute("SELECT COUNT(*) as total_votes FROM votes")
        total_votes = cursor.fetchone()['total_votes']

        # 参与人数（按 session_id 去重）
        cursor.execute("SELECT COUNT(DISTINCT session_id) as total_users FROM votes")
        total_users = cursor.fetchone()['total_users']

        # 各维度投票数
        cursor.execute('''
            SELECT d.label, COUNT(v.id) as vote_count
            FROM dimensions d
            LEFT JOIN votes v ON d.dimension_id = v.dimension_id
            WHERE d.is_active = 1
            GROUP BY d.dimension_id, d.label
            ORDER BY d.display_order
        ''')
        dimension_stats = [dict(row) for row in cursor.fetchall()]

        # 各图片对的投票数（使用计数器）
        cursor.execute('''
            SELECT
                ip.pair_id,
                ip.location1,
                ip.location2,
                ip.image1_url,
                ip.image2_url,
                (ip.image1_unique_count + ip.image1_safer_count + ip.image1_livelier_count +
                 ip.image1_beautiful_count + ip.image1_wealthier_count + ip.image1_boring_count) as image1_total,
                (ip.image2_unique_count + ip.image2_safer_count + ip.image2_livelier_count +
                 ip.image2_beautiful_count + ip.image2_wealthier_count + ip.image2_boring_count) as image2_total,
                (ip.equal_unique_count + ip.equal_safer_count + ip.equal_livelier_count +
                 ip.equal_beautiful_count + ip.equal_wealthier_count + ip.equal_boring_count) as equal_total,
                COUNT(v.id) as vote_count
            FROM image_pairs ip
            LEFT JOIN votes v ON ip.pair_id = v.pair_id
            WHERE ip.is_active = 1
            GROUP BY ip.pair_id, ip.location1, ip.location2
            ORDER BY vote_count DESC
        ''')
        pair_stats = [dict(row) for row in cursor.fetchall()]

        conn.close()

        return jsonify({
            'success': True,
            'data': {
                'total_votes': total_votes,
                'total_users': total_users,
                'dimension_stats': dimension_stats,
                'pair_stats': pair_stats
            }
        })

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/migrate-statistics', methods=['POST'])
def migrate_statistics():
    """将现有的votes表数据迁移到新的统计表结构"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # 清空新的统计表
        cursor.execute('DELETE FROM image_statistics')
        cursor.execute('DELETE FROM pair_statistics')

        # 获取votes表中的统计数据
        cursor.execute('''
            SELECT
                v.pair_id,
                v.dimension_id,
                v.choice,
                ip.image1_url,
                ip.image2_url
            FROM votes v
            JOIN image_pairs ip ON v.pair_id = ip.pair_id
            ORDER BY v.pair_id, v.dimension_id, v.created_at
        ''')

        votes = cursor.fetchall()

        # 按pair_id和dimension_id分组处理
        from collections import defaultdict
        grouped_data = {}

        for vote in votes:
            key = (vote['pair_id'], vote['dimension_id'])
            if key not in grouped_data:
                grouped_data[key] = {'image1': 0, 'image2': 0, 'equal': 0, 'image1_url': vote['image1_url'], 'image2_url': vote['image2_url']}
            grouped_data[key][vote['choice']] += 1

        # 更新图片对统计
        for key, stats in grouped_data.items():
            pair_id, dimension_id = key
            total_comparisons = stats['image1'] + stats['image2'] + stats['equal']

            cursor.execute('''
                INSERT INTO pair_statistics
                (pair_id, dimension_id, image1_selected, image2_selected, equal_selected, total_comparisons)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (pair_id, dimension_id, stats['image1'], stats['image2'], stats['equal'], total_comparisons))

            # 更新单张图片统计
            image1_url = stats['image1_url']
            image2_url = stats['image2_url']

            # 图片1统计
            cursor.execute('''
                INSERT OR REPLACE INTO image_statistics
                (image_url, dimension_id, times_selected, times_shown)
                VALUES (?, ?, ?, ?)
            ''', (image1_url, dimension_id, stats['image1'], total_comparisons))

            # 图片2统计
            cursor.execute('''
                INSERT OR REPLACE INTO image_statistics
                (image_url, dimension_id, times_selected, times_shown)
                VALUES (?, ?, ?, ?)
            ''', (image2_url, dimension_id, stats['image2'], total_comparisons))

        conn.commit()
        conn.close()

        return jsonify({
            'success': True,
            'message': f'已迁移 {len(votes)} 条投票记录到新的统计表结构，处理了 {len(grouped_data)} 个图片对-维度组合'
        })

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/image-statistics', methods=['GET'])
def get_image_statistics():
    """获取单张图片在各维度的被选择次数统计"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # 获取图片对信息
        cursor.execute('''
            SELECT pair_id, image1_url, image2_url, location1, location2
            FROM image_pairs
            WHERE is_active = 1
            ORDER BY pair_id
        ''')

        pairs = cursor.fetchall()
        image_stats = []

        for pair in pairs:
            # 获取图片1的统计
            cursor.execute('''
                SELECT dimension_id, times_selected, times_shown
                FROM image_statistics
                WHERE image_url = ?
            ''', (pair['image1_url'],))

            image1_dimensions = {}
            image1_total_selected = 0
            for row in cursor.fetchall():
                image1_dimensions[row['dimension_id']] = {
                    'selected': row['times_selected'],
                    'shown': row['times_shown']
                }
                image1_total_selected += row['times_selected']

            # 获取图片2的统计
            cursor.execute('''
                SELECT dimension_id, times_selected, times_shown
                FROM image_statistics
                WHERE image_url = ?
            ''', (pair['image2_url'],))

            image2_dimensions = {}
            image2_total_selected = 0
            for row in cursor.fetchall():
                image2_dimensions[row['dimension_id']] = {
                    'selected': row['times_selected'],
                    'shown': row['times_shown']
                }
                image2_total_selected += row['times_selected']

            # 获取图片对的统计
            cursor.execute('''
                SELECT dimension_id, image1_selected, image2_selected, equal_selected, total_comparisons
                FROM pair_statistics
                WHERE pair_id = ?
            ''', (pair['pair_id'],))

            pair_dimensions = {}
            for row in cursor.fetchall():
                pair_dimensions[row['dimension_id']] = {
                    'image1_selected': row['image1_selected'],
                    'image2_selected': row['image2_selected'],
                    'equal_selected': row['equal_selected'],
                    'total': row['total_comparisons']
                }

            image_stats.append({
                'pair_id': pair['pair_id'],
                'image1_url': pair['image1_url'],
                'image2_url': pair['image2_url'],
                'location1': pair['location1'],
                'location2': pair['location2'],
                'image1_stats': {
                    'dimensions': image1_dimensions,
                    'total_selected': image1_total_selected
                },
                'image2_stats': {
                    'dimensions': image2_dimensions,
                    'total_selected': image2_total_selected
                },
                'pair_stats': pair_dimensions
            })

        conn.close()
        return jsonify({'success': True, 'data': image_stats})

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/dimension-progress', methods=['GET'])
def get_dimension_progress():
    """获取各维度的完成进度"""
    dimension_id = request.args.get('dimension_id')

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        if dimension_id:
            # 获取特定维度的进度
            cursor.execute('''
                SELECT
                    ip.pair_id,
                    ip.location1,
                    ip.location2,
                    COUNT(v.id) as vote_count,
                    CASE
                        WHEN COUNT(v.id) >= 20 THEN 'completed'
                        ELSE 'in_progress'
                    END as status
                FROM image_pairs ip
                LEFT JOIN votes v ON ip.pair_id = v.pair_id AND v.dimension_id = ?
                WHERE ip.is_active = 1
                GROUP BY ip.pair_id, ip.location1, ip.location2
                ORDER BY vote_count DESC
            ''', (dimension_id,))
            rows = cursor.fetchall()
            progress = [dict(row) for row in rows]

            total_pairs = len(progress)
            completed_pairs = sum(1 for p in progress if p['vote_count'] >= 20)

            result = {
                'dimension_id': dimension_id,
                'total_pairs': total_pairs,
                'completed_pairs': completed_pairs,
                'in_progress_pairs': total_pairs - completed_pairs,
                'completion_rate': round(completed_pairs / total_pairs * 100, 2) if total_pairs > 0 else 0,
                'pairs': progress
            }
        else:
            # 获取所有维度的概览
            cursor.execute('''
                SELECT
                    d.dimension_id,
                    d.label,
                    COUNT(DISTINCT ip.pair_id) as total_pairs,
                    SUM(CASE WHEN vote_counts.vote_count >= 20 THEN 1 ELSE 0 END) as completed_pairs
                FROM dimensions d
                CROSS JOIN image_pairs ip
                LEFT JOIN (
                    SELECT pair_id, dimension_id, COUNT(*) as vote_count
                    FROM votes
                    GROUP BY pair_id, dimension_id
                ) vote_counts ON vote_counts.pair_id = ip.pair_id AND vote_counts.dimension_id = d.dimension_id
                WHERE d.is_active = 1 AND ip.is_active = 1
                GROUP BY d.dimension_id, d.label
                ORDER BY d.display_order
            ''')
            rows = cursor.fetchall()

            result = {
                'dimensions': [
                    {
                        'dimension_id': row['dimension_id'],
                        'label': row['label'],
                        'total_pairs': row['total_pairs'],
                        'completed_pairs': row['completed_pairs'] or 0,
                        'in_progress_pairs': row['total_pairs'] - (row['completed_pairs'] or 0),
                        'completion_rate': round((row['completed_pairs'] or 0) / row['total_pairs'] * 100, 2) if row['total_pairs'] > 0 else 0
                    }
                    for row in rows
                ]
            }

        conn.close()
        return jsonify({'success': True, 'data': result})

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/statistics')
def statistics():
    """统计页面"""
    return render_template('statistics.html')

@app.route('/admin')
def admin():
    """管理面板"""
    return render_template('admin.html')

if __name__ == '__main__':
    # 确保数据库已初始化
    # 注意：init_database() 使用 CREATE TABLE IF NOT EXISTS 和 INSERT OR IGNORE
    # 所以即使数据库已存在，调用它也不会破坏已有数据，只会：
    # 1. 创建缺失的表（如果表不存在）
    # 2. 插入缺失的基础数据（如果数据不存在）
    # 3. 保留所有已有的投票记录、用户数据等
    print("检查数据库初始化状态...")
    
    # 检查数据库文件是否存在
    if not os.path.exists(DB_FILE):
        print(f"数据库文件 {DB_FILE} 不存在，正在创建新数据库...")
        init_database()
        print("✓ 数据库初始化完成！")
    else:
        # 即使文件存在，也调用 init_database() 来确保：
        # - 所有表都存在（如果之前表结构不完整）
        # - 基础数据存在（维度数据等）
        # 由于使用了 IF NOT EXISTS 和 INSERT OR IGNORE，不会影响已有数据
        print(f"数据库文件 {DB_FILE} 已存在，检查表结构...")
        init_database()
        print("✓ 数据库检查完成，所有表和数据已就绪！")
    
    # 显示数据库状态
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # 检查各表的记录数
        cursor.execute("SELECT COUNT(*) FROM dimensions")
        dim_count = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM votes")
        vote_count = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM reports")
        report_count = cursor.fetchone()[0]
        
        conn.close()
        
        print(f"\n数据库状态:")
        print(f"  - 维度数量: {dim_count}")
        print(f"  - 投票记录: {vote_count}")
        print(f"  - 报告记录: {report_count}")
        print(f"\n应用启动中...")
    except Exception as e:
        print(f"警告: 无法读取数据库状态: {e}")

    app.run(debug=True, host='0.0.0.0', port=5000)