## 维度说明（Dimensions）

本项目中的“维度”用于定义评估问题（如“哪个地方看起来更独特？”），并决定投票统计的分组方式。

### 数据结构（数据库表：dimensions）
- `dimension_id`：维度唯一标识（如 `unique`, `safer`）。
- `label`：英文标题（兼容字段，前端不再直接显示）。
- `description`：中文标题（用于前端展示，例如“哪个地方看起来更独特？”）。
- `display_order`：显示顺序（从 1 开始）。
- `is_active`：是否启用该维度。

后端在 `/api/dimensions` 接口中，会将 `description` 覆盖为返回数据里的 `label` 字段，以便前端直接显示中文标题。

### 前端展示
- 页面顶部问题文案显示为当前维度的中文标题（来自 `description`）。
- 维度下拉菜单中各项也显示中文标题。

### 直达链接（按路径选择维度）
支持通过路径参数直接选择维度：
- `http://127.0.0.1:5000/1`：选择 `display_order = 1` 的维度。
- `http://127.0.0.1:5000/2`：选择 `display_order = 2` 的维度。
- `http://127.0.0.1:5000/unique`：按 `dimension_id = 'unique'` 精确匹配。

后端路由 `/ <dim_key>` 解析规则：
- 纯数字：按 `display_order` 匹配。
- 非数字：按 `dimension_id` 精确匹配。
找不到匹配项时回退到默认维度（维度列表第一个）。

### 当前维度清单

| 序号（display_order） | 维度编号（dimension_id） | 维度名称（中文）             |
| --- | --- | --- |
| 1 | `unique`   | 哪个地方看起来更独特？ |
| 2 | `safer`    | 哪个地方看起来更安全？ |
| 3 | `livelier` | 哪个地方看起来更有活力？ |
| 4 | `beautiful`| 哪个地方更美丽？ |
| 5 | `wealthier`| 哪个地方看起来更富裕？ |
| 6 | `boring`   | 哪个地方看起来更无聊？ |

### 与投票/图片逻辑的关系（简要）
- 图片对从 `data/` 目录动态随机生成，且仅限制“单张图片在单维度被选中的次数 < 20”。
- 提交投票时会记录 `dimension_id`，统计接口按维度聚合。

### 当前已配置的维度清单
以下为数据库中默认插入并启用的维度（`display_order` 从 1 开始）：

| display_order | dimension_id | 中文说明 |
| --- | --- | --- |
| 1 | unique | 哪个地方看起来更独特？ |
| 2 | safer | 哪个地方看起来更安全？ |
| 3 | livelier | 哪个地方看起来更有活力？ |
| 4 | beautiful | 哪个地方更美丽？ |
| 5 | wealthier | 哪个地方看起来更富裕？ |
| 6 | boring | 哪个地方看起来更无聊？ |

# Place Pulse - 城市感知实验平台

基于Flask + MySQL + HTML/CSS/JS的城市街景比较实验平台，用于收集人们对城市环境的主观感受。

## 项目简介

Place Pulse是一个数据收集平台，通过让用户对比两张街景图片并选择哪一张更符合特定描述（如"更安全"、"更美丽"等），来量化人们对城市环境的主观感受。

## 功能特性

- ✨ 多维度评估（安全性、活力、美观度等）
- 🖼️ 图片对比实验
- 🎯 **智能投票限制 - 每个图片对在每个维度最多20票**
- 📊 实时进度显示和完成度监控
- 📈 详细统计数据和管理面板
- 📱 响应式设计，支持移动端
- 🔒 会话管理和数据追踪
- 🚨 不良图片举报功能
- 🎨 流畅的动画和交互效果

## 技术栈

- **后端**: Flask (Python)
- **数据库**: MySQL 8.0+
- **前端**: HTML5, CSS3, JavaScript (原生)
- **样式**: 自定义CSS（无框架依赖）

## 项目结构

```
place-pulse/
│
├── app.py                  # Flask主应用
├── database.sql            # 数据库初始化脚本
├── requirements.txt        # Python依赖
├── .env.example           # 环境变量示例
│
├── templates/             # HTML模板
│   ├── index.html         # 主实验页面
│   └── statistics.html    # 统计页面
│
└── static/                # 静态资源
    ├── css/
    │   └── style.css      # 样式文件
    └── js/
        └── app.js         # JavaScript逻辑
```

## 数据库设计

### 主要表结构

1. **users** - 用户信息表
   - 存储用户基本信息（年龄、性别、城市等）

2. **dimensions** - 维度/问题表
   - 存储评估维度（安全性、活力等）

3. **image_pairs** - 图片对表
   - 存储待比较的图片对

4. **votes** - 投票记录表
   - 存储用户的选择记录

5. **reports** - 图片报告表
   - 存储用户举报的不良图片

## 安装部署

### 1. 环境要求

- Python 3.8+
- MySQL 8.0+
- pip

### 2. 安装依赖

```bash
# 安装Python依赖
pip install -r requirements.txt
```

### 3. 配置数据库

```bash
# 登录MySQL
mysql -u root -p

# 执行数据库初始化脚本
source database.sql

# 或者直接导入
mysql -u root -p < database.sql
```

### 4. 配置应用

编辑 `app.py` 中的数据库配置：

```python
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': 'your_password',  # 修改为你的MySQL密码
    'database': 'place_pulse',
    'charset': 'utf8mb4',
    'cursorclass': pymysql.cursors.DictCursor
}
```

### 5. 运行应用

```bash
python app.py
```

应用将在 `http://localhost:5000` 启动

## 页面访问

### 主要页面

- **实验页面**: http://localhost:5000
  - 进行图片对比和投票
  - 实时显示投票进度
  - 自动维度切换

- **统计页面**: http://localhost:5000/statistics
  - 查看总投票数
  - 各维度投票统计
  - 图片对投票分布

- **管理面板**: http://localhost:5000/admin
  - 查看各维度完成度
  - 监控图片对投票进度
  - 详细数据表格展示

## 核心功能详解

### 🎯 投票限制机制

每个图片对在每个维度中有**20票上限**：

1. **智能过滤**: 后端自动过滤已达到20票的图片对
2. **进度显示**: 实时显示当前图片对的投票进度（如：15/20票）
3. **维度完成**: 当维度内所有图片对都达到20票时，自动切换到下一个维度
4. **优先级排序**: 优先显示投票数较少的图片对，确保数据均衡

详细说明请查看 [VOTING_LIMIT.md](VOTING_LIMIT.md)

## 使用说明

### 用户端

1. 访问主页 `http://localhost:5000`
2. 查看问题并对比两张图片
3. 点击数字按钮 (1 或 2) 选择更符合描述的图片
4. 如果两张图片相同，点击 "photos are equal"
5. 完成一组问题后会自动切换到下一个维度

### 统计页面

访问 `http://localhost:5000/statistics` 查看：
- 总投票数
- 各维度投票统计
- 各图片对的投票分布

### API接口

#### 获取所有维度
```
GET /api/dimensions
```

#### 获取图片对（智能过滤）
```
GET /api/image-pair?dimension_id=unique
```
**返回**: 该维度下投票数<20的图片对，包含当前投票进度

**响应示例**:
```json
{
  "success": true,
  "data": {
    "pair_id": "pair_001",
    "image1_url": "...",
    "image2_url": "...",
    "location1": "Urban Street A",
    "location2": "Urban Street B",
    "vote_count": 15,
    "votes_needed": 5
  }
}
```

#### 提交投票
```
POST /api/vote
Content-Type: application/json

{
  "pair_id": "pair_001",
  "dimension_id": "unique",
  "choice": "1"  // "1", "2", or "equal"
}
```

#### 报告图片
```
POST /api/report
Content-Type: application/json

{
  "pair_id": "pair_001",
  "image_number": 1,
  "reason": "Inappropriate content"
}
```

#### 获取统计数据
```
GET /api/statistics
```

#### 获取维度完成进度（新增）
```
GET /api/dimension-progress
GET /api/dimension-progress?dimension_id=unique
```
**功能**: 查看各维度和图片对的完成情况

**响应示例**:
```json
{
  "success": true,
  "data": {
    "dimensions": [
      {
        "dimension_id": "unique",
        "label": "Which place looks more unique?",
        "total_pairs": 5,
        "completed_pairs": 3,
        "in_progress_pairs": 2,
        "completion_rate": 60.0
      }
    ]
  }
}
```

## 自定义配置

### 添加新的维度

在数据库中插入新记录：

```sql
INSERT INTO dimensions (dimension_id, label, description, display_order) 
VALUES ('creative', 'Which place looks more creative?', '哪个地方看起来更有创意？', 7);
```

### 添加新的图片对

```sql
INSERT INTO image_pairs (pair_id, image1_url, image2_url, location1, location2) 
VALUES (
    'pair_006', 
    'https://example.com/image1.jpg',
    'https://example.com/image2.jpg',
    'Location A',
    'Location B'
);
```

### 修改问题数量

在 `static/js/app.js` 中修改：

```javascript
let totalQuestions = 5;  // 修改为你想要的数量
```

## 界面预览

界面设计遵循以下原则：
- 简洁直观的布局
- 清晰的视觉层次
- 流畅的动画效果
- 响应式设计

主要特点：
- 大标题显示当前问题
- 下拉菜单切换不同维度
- 并排显示两张待比较图片
- 大按钮方便快速选择
- 进度指示器显示完成状态

## 性能优化建议

1. **图片优化**
   - 使用CDN加速图片加载
   - 压缩图片文件大小
   - 使用WebP格式

2. **数据库优化**
   - 为常用查询字段添加索引
   - 定期清理旧数据
   - 使用连接池

3. **缓存策略**
   - 静态资源使用浏览器缓存
   - API响应使用Redis缓存
   - 图片使用CDN缓存

## 安全建议

1. **输入验证**
   - 验证所有用户输入
   - 防止SQL注入
   - 防止XSS攻击

2. **会话管理**
   - 使用强随机密钥
   - 设置会话过期时间
   - 使用HTTPS

3. **访问控制**
   - 限制API调用频率
   - 记录异常访问
   - 实现IP黑名单

## 扩展功能建议

1. **用户系统**
   - 用户注册/登录
   - 个人投票历史
   - 成就系统

2. **数据分析**
   - 地区差异分析
   - 人口统计学分析
   - 机器学习模型训练

3. **社交功能**
   - 分享结果到社交媒体
   - 用户评论讨论
   - 排行榜

## 常见问题

**Q: 数据库连接失败？**
A: 检查MySQL服务是否启动，确认用户名和密码是否正确。

**Q: 图片加载缓慢？**
A: 建议使用图床或CDN服务托管图片。

**Q: 如何重置实验数据？**
A: 执行以下SQL清空投票记录：
```sql
TRUNCATE TABLE votes;
TRUNCATE TABLE reports;
```

**Q: 如何备份数据？**
A: 使用mysqldump命令：
```bash
mysqldump -u root -p place_pulse > backup.sql
```

## 许可证

MIT License

## 贡献

欢迎提交Issue和Pull Request！

## 联系方式

如有问题或建议，请通过以下方式联系：
- 提交GitHub Issue
- 发送邮件至项目维护者

## 致谢

本项目受MIT Media Lab的Place Pulse项目启发。

---

**开发者**: Claude
**版本**: 1.0.0
**最后更新**: 2025-10-29
