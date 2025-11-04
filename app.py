from flask import Flask, render_template, request, jsonify, session, send_from_directory
import pymysql
import uuid
from datetime import datetime
import os
import random

app = Flask(__name__)
app.secret_key = os.urandom(24)

# 数据库配置
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': 'Yu6237825',  # MySQL数据库密码
    'database': 'place_pulse',
    'charset': 'utf8mb4',
    'cursorclass': pymysql.cursors.DictCursor
}

def get_db_connection():
    """获取数据库连接"""
    try:
        conn = pymysql.connect(**DB_CONFIG)
        print("[DB] 数据库连接成功")
        return conn
    except Exception as e:
        print(f"[DB ERROR] 数据库连接失败: {str(e)}")
        raise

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
    """
    # 提取文件名（去掉路径）
    img1 = image1_url.split('/')[-1] if '/' in image1_url else image1_url
    img2 = image2_url.split('/')[-1] if '/' in image2_url else image2_url
    
    # 排序后拼接，确保顺序一致性
    sorted_urls = sorted([img1, img2])
    return f"pair_{sorted_urls[0]}_{sorted_urls[1]}"

def init_session():
    """初始化会话"""
    if 'session_id' not in session:
        session['session_id'] = str(uuid.uuid4())
    return session['session_id']

@app.route('/')
def index():
    """主页"""
    init_session()
    return render_template('index.html')

@app.route('/data/<filename>')
def serve_data(filename):
    """提供data文件夹中的图片文件"""
    # 使用绝对路径确保能找到data文件夹
    data_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
    
    # 安全检查：防止路径遍历攻击（只允许文件名，不允许路径分隔符）
    if '..' in filename or '/' in filename or '\\' in filename:
        return "Invalid filename", 400
    
    # 规范化文件名（去掉URL编码等）
    filename = os.path.basename(filename)
    
    # 检查文件是否存在
    file_path = os.path.join(data_dir, filename)
    if not os.path.exists(file_path):
        # 记录错误以便调试
        print(f"[ERROR] 图片文件不存在: {file_path}")
        print(f"[DEBUG] data_dir: {data_dir}")
        print(f"[DEBUG] filename: {filename}")
        return f"File not found: {filename}", 404
    
    return send_from_directory(data_dir, filename)

@app.route('/api/dimensions', methods=['GET'])
def get_dimensions():
    """获取所有维度"""
    print("[API] /api/dimensions 被调用")
    conn = None
    try:
        print("[DEBUG] 尝试连接数据库...")
        conn = get_db_connection()
        print("[DEBUG] 数据库连接成功")
        
        with conn.cursor() as cursor:
            print("[DEBUG] 执行SQL查询...")
            cursor.execute("""
                SELECT dimension_id, label, description, display_order
                FROM dimensions
                WHERE is_active = TRUE
                ORDER BY display_order
            """)
            dimensions = cursor.fetchall()
            print(f"[DEBUG] 从数据库获取到 {len(dimensions)} 个维度")
            
            if len(dimensions) == 0:
                print("[WARN] 数据库中没有激活的维度")
            
            # 将label字段改为中文（使用description字段，如果description为空则使用label）
            for dim in dimensions:
                original_label = dim.get('label', '')
                if dim.get('description'):
                    dim['label'] = dim['description']  # 使用中文描述作为显示标签
                    print(f"[DEBUG] 维度 {dim['dimension_id']}: '{original_label}' -> '{dim['label']}'")
        
        if conn:
            conn.close()
            print("[DEBUG] 数据库连接已关闭")
        
        print(f"[API] /api/dimensions 返回成功，共 {len(dimensions)} 个维度")
        return jsonify({'success': True, 'data': dimensions})
        
    except pymysql.Error as e:
        import traceback
        error_msg = f"数据库错误: {str(e)} (错误代码: {e.args[0] if e.args else 'N/A'})"
        print(f"[ERROR] /api/dimensions 数据库错误: {error_msg}")
        print(traceback.format_exc())
        if conn:
            try:
                conn.close()
            except:
                pass
        return jsonify({
            'success': False, 
            'error': error_msg,
            'type': 'database_error'
        }), 500
    except Exception as e:
        import traceback
        error_msg = f"未知错误: {str(e)}"
        print(f"[ERROR] /api/dimensions 发生异常: {error_msg}")
        print(traceback.format_exc())
        if conn:
            try:
                conn.close()
            except:
                pass
        return jsonify({
            'success': False, 
            'error': error_msg,
            'type': 'unknown_error'
        }), 500

@app.route('/api/image-pair', methods=['GET'])
def get_image_pair():
    """获取图片对 - 直接从data文件夹读取图片文件，随机选择2张组成对，确保每张图片在该维度被选择次数<20"""
    dimension_id = request.args.get('dimension_id', 'unique')
    max_attempts = 100  # 最多尝试次数（增加尝试次数，因为只限制单张图片）
    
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
        with conn.cursor() as cursor:
            
            # 尝试随机选择一对图片，确保：
            # 两张图片各自在该维度被选择次数 < 20
            # （图片对不做次数限制）
            for attempt in range(max_attempts):
                # 从文件列表中随机选择2张不同的图片
                img1_filename, img2_filename = random.sample(image_files, 2)
                
                # 规范化图片URL（只使用文件名）
                image1_url = img1_filename
                image2_url = img2_filename
                
                # 生成pair_id
                pair_id = generate_pair_id(image1_url, image2_url)
                
                # 查询图片1在该维度被选择的次数
                # pair_id格式为 pair_img1_img2（已排序）
                # 如果pair_id以 pair_img1_ 开头且choice='1'，说明选择了图片1（在位置1）
                # 如果pair_id以 pair_*_img1 结尾且choice='2'，说明选择了图片1（在位置2）
                cursor.execute("""
                    SELECT COUNT(*) as selected_count
                    FROM votes
                    WHERE dimension_id = %s
                    AND (
                        (pair_id LIKE %s AND choice = '1')
                        OR (pair_id LIKE %s AND choice = '2')
                    )
                """, (dimension_id, f'pair_{img1_filename}_%', f'pair_%_{img1_filename}'))
                
                img1_selected = cursor.fetchone()['selected_count']
                
                # 查询图片2在该维度被选择的次数
                cursor.execute("""
                    SELECT COUNT(*) as selected_count
                    FROM votes
                    WHERE dimension_id = %s
                    AND (
                        (pair_id LIKE %s AND choice = '1')
                        OR (pair_id LIKE %s AND choice = '2')
                    )
                """, (dimension_id, f'pair_{img2_filename}_%', f'pair_%_{img2_filename}'))
                
                img2_selected = cursor.fetchone()['selected_count']
                
                # 检查条件：仅限制每张图片被选择次数<20（不再限制图片对投票数）
                if img1_selected < 20 and img2_selected < 20:
                    # 查询图片对在当前维度的投票数（仅用于显示，不做限制）
                    cursor.execute("""
                        SELECT COUNT(*) as vote_count
                        FROM votes
                        WHERE pair_id = %s AND dimension_id = %s
                    """, (pair_id, dimension_id))
                    pair_vote_count = cursor.fetchone()['vote_count']
                    
                    conn.close()
                    return jsonify({
                        'success': True,
                        'data': {
                            'pair_id': pair_id,
                            'image1_url': normalize_image_url(image1_url),  # 规范化URL，确保格式为 /data/文件名
                            'image2_url': normalize_image_url(image2_url),
                            'location1': '',  # 不使用location
                            'location2': '',
                            'vote_count': pair_vote_count,  # 仅用于显示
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
        with conn.cursor() as cursor:
            cursor.execute("""
                INSERT INTO votes (user_id, pair_id, dimension_id, choice, session_id, ip_address, user_agent)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (session.get('user_id'), pair_id, dimension_id, choice, session_id, ip_address, user_agent))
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
            return jsonify({'success': False, 'error': '缺少必需字段'}), 400
        
        session_id = init_session()
        ip_address = request.remote_addr
        
        conn = get_db_connection()
        with conn.cursor() as cursor:
            cursor.execute("""
                INSERT INTO reports (pair_id, image_number, reason, session_id, ip_address)
                VALUES (%s, %s, %s, %s, %s)
            """, (pair_id, image_number, reason, session_id, ip_address))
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
        with conn.cursor() as cursor:
            # 总投票数
            cursor.execute("SELECT COUNT(*) as total_votes FROM votes")
            total_votes = cursor.fetchone()['total_votes']
            
            # 各维度投票数
            cursor.execute("""
                SELECT d.dimension_id, d.label, d.description, COUNT(v.id) as vote_count
                FROM dimensions d
                LEFT JOIN votes v ON d.dimension_id = v.dimension_id
                WHERE d.is_active = TRUE
                GROUP BY d.dimension_id, d.label, d.description
                ORDER BY d.display_order
            """)
            dimension_stats = cursor.fetchall()
            
            # 将label字段改为中文（使用description字段）
            for stat in dimension_stats:
                if stat.get('description'):
                    stat['label'] = stat['description']
            
            # 各图片对的投票数
            cursor.execute("""
                SELECT 
                    ip.pair_id,
                    ip.location1,
                    ip.location2,
                    COUNT(v.id) as vote_count
                FROM image_pairs ip
                LEFT JOIN votes v ON ip.pair_id = v.pair_id
                WHERE ip.is_active = TRUE
                GROUP BY ip.pair_id, ip.location1, ip.location2
                ORDER BY vote_count DESC
            """)
            pair_stats = cursor.fetchall()
        
        conn.close()
        
        return jsonify({
            'success': True,
            'data': {
                'total_votes': total_votes,
                'dimension_stats': dimension_stats,
                'pair_stats': pair_stats
            }
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/dimension-progress', methods=['GET'])
def get_dimension_progress():
    """获取各维度的完成进度"""
    dimension_id = request.args.get('dimension_id')
    
    try:
        conn = get_db_connection()
        with conn.cursor() as cursor:
            if dimension_id:
                # 获取特定维度的进度
                cursor.execute("""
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
                    LEFT JOIN votes v ON ip.pair_id = v.pair_id AND v.dimension_id = %s
                    WHERE ip.is_active = TRUE
                    GROUP BY ip.pair_id, ip.location1, ip.location2
                    ORDER BY vote_count DESC
                """, (dimension_id,))
                progress = cursor.fetchall()
                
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
                cursor.execute("""
                    SELECT 
                        d.dimension_id,
                        d.label,
                        d.description,
                        COUNT(DISTINCT ip.pair_id) as total_pairs,
                        SUM(CASE WHEN vote_counts.vote_count >= 20 THEN 1 ELSE 0 END) as completed_pairs
                    FROM dimensions d
                    CROSS JOIN image_pairs ip
                    LEFT JOIN (
                        SELECT pair_id, dimension_id, COUNT(*) as vote_count
                        FROM votes
                        GROUP BY pair_id, dimension_id
                    ) vote_counts ON vote_counts.pair_id = ip.pair_id AND vote_counts.dimension_id = d.dimension_id
                    WHERE d.is_active = TRUE AND ip.is_active = TRUE
                    GROUP BY d.dimension_id, d.label, d.description
                    ORDER BY d.display_order
                """)
                dimensions = cursor.fetchall()
                
                result = {
                    'dimensions': [
                        {
                            'dimension_id': dim['dimension_id'],
                            'label': dim.get('description') or dim['label'],  # 使用中文描述
                            'total_pairs': dim['total_pairs'],
                            'completed_pairs': dim['completed_pairs'] or 0,
                            'in_progress_pairs': dim['total_pairs'] - (dim['completed_pairs'] or 0),
                            'completion_rate': round((dim['completed_pairs'] or 0) / dim['total_pairs'] * 100, 2) if dim['total_pairs'] > 0 else 0
                        }
                        for dim in dimensions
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
    app.run(debug=True, host='0.0.0.0', port=5000)
