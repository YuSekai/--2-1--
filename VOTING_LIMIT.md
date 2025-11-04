# 投票限制功能说明

## 🎯 核心功能

### 20票上限机制

每个图片对在每个维度中只能被评估最多 **20次**。当达到20票后，该图片对将不再在该维度中出现。

## 🔄 工作流程

### 1. 后端过滤逻辑

在 `app.py` 的 `get_image_pair()` 函数中：

```python
# 只返回投票数 < 20 的图片对
cursor.execute("""
    SELECT 
        ip.pair_id,
        ip.image1_url,
        ip.image2_url,
        ip.location1,
        ip.location2,
        COUNT(v.id) as vote_count
    FROM image_pairs ip
    LEFT JOIN votes v ON ip.pair_id = v.pair_id AND v.dimension_id = %s
    WHERE ip.is_active = TRUE
    GROUP BY ip.pair_id
    HAVING vote_count < 20  -- 关键过滤条件
    ORDER BY vote_count ASC, RAND()
    LIMIT 1
""", (dimension_id,))
```

**关键点**：
- `HAVING vote_count < 20` 确保只返回未完成的图片对
- `ORDER BY vote_count ASC` 优先返回投票数少的图片对
- `RAND()` 添加随机性，避免总是同一个图片对

### 2. 维度完成检测

当某个维度的所有图片对都达到20票时：
- API返回 `error: "dimension_complete"`
- 前端显示维度完成提示
- 自动切换到下一个未完成的维度

### 3. 实时进度显示

**图片对进度条**：
```
当前图片对已收集: 15/20 票
[████████████░░░░░░░░] 75%
```

**维度下拉菜单**：
```
Which place looks more unique?
哪个地方看起来更独特？
3/5 图片对已完成 (60%) ✓
```

## 📊 新增API接口

### 1. 获取维度完成进度

**接口**: `GET /api/dimension-progress`

**参数**:
- `dimension_id` (可选) - 获取特定维度的详细进度

**不带参数 - 获取所有维度概览**:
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
      },
      ...
    ]
  }
}
```

**带参数 - 获取特定维度详细数据**:
```json
{
  "success": true,
  "data": {
    "dimension_id": "unique",
    "total_pairs": 5,
    "completed_pairs": 3,
    "in_progress_pairs": 2,
    "completion_rate": 60.0,
    "pairs": [
      {
        "pair_id": "pair_001",
        "location1": "Urban Street A",
        "location2": "Urban Street B",
        "vote_count": 20,
        "status": "completed"
      },
      {
        "pair_id": "pair_002",
        "location1": "Coastal View A",
        "location2": "Coastal View B",
        "vote_count": 15,
        "status": "in_progress"
      },
      ...
    ]
  }
}
```

### 2. 优化的图片对API

**接口**: `GET /api/image-pair?dimension_id=unique`

**返回数据增强**:
```json
{
  "success": true,
  "data": {
    "pair_id": "pair_002",
    "image1_url": "https://...",
    "image2_url": "https://...",
    "location1": "Location A",
    "location2": "Location B",
    "vote_count": 15,
    "votes_needed": 5
  }
}
```

**维度完成时返回**:
```json
{
  "success": false,
  "error": "dimension_complete",
  "message": "当前维度的所有图片对已完成20次投票"
}
```

## 🎨 前端交互

### 1. 进度显示

**位置**: 问题标题下方

```html
<div class="vote-progress">
  <div class="progress-bar">
    <div class="progress-bar-fill" style="width: 75%"></div>
  </div>
  <div class="progress-text">
    当前图片对已收集: <span class="current">15/20</span> 票
  </div>
</div>
```

### 2. 维度切换提示

当用户完成某个维度的最后一个图片对时：

```
🎉 维度完成！

您已完成 "Which place looks more unique?" 维度的所有图片评估。
所有图片对在此维度都已收集到20次投票！

[切换到下一个维度]
```

### 3. 智能维度切换

- 自动跳过已完成的维度
- 循环查找未完成的维度
- 如果所有维度都完成，显示总完成提示

## 📱 管理面板

访问 `http://localhost:5000/admin` 查看：

### 维度完成度卡片
```
┌─────────────────────────────┐
│ Which place looks safer?    │
│ 3 / 5 已完成        60% ✓   │
│ [████████████░░░░░░░░]      │
│ 2 个图片对进行中             │
└─────────────────────────────┘
```

### 详细数据表
| 状态 | 图片对 | 投票数 | 进度 |
|------|--------|--------|------|
| ● 已完成 | Urban Street A vs Urban Street B | 20/20 | [████████████████████] |
| ● 进行中 | Coastal View A vs Coastal View B | 15/20 | [███████████████░░░░░] |

## 🔧 配置选项

### 修改投票上限

在 `app.py` 中修改SQL查询的阈值：

```python
# 将 20 改为其他值
HAVING vote_count < 30  # 改为30票上限
```

同时需要在前端 `app.js` 中同步修改：

```javascript
const voteCount = currentPair.vote_count || 0;
const percentage = (voteCount / 30) * 100;  // 改为30
```

### 修改排序策略

**优先显示投票少的**（当前策略）:
```sql
ORDER BY vote_count ASC, RAND()
```

**完全随机**:
```sql
ORDER BY RAND()
```

**优先显示投票多的**（不推荐）:
```sql
ORDER BY vote_count DESC, RAND()
```

## 📈 数据分析

### 查询各维度完成情况

```sql
SELECT 
    d.label,
    COUNT(DISTINCT ip.pair_id) as total_pairs,
    SUM(CASE WHEN vote_counts.cnt >= 20 THEN 1 ELSE 0 END) as completed_pairs
FROM dimensions d
CROSS JOIN image_pairs ip
LEFT JOIN (
    SELECT pair_id, dimension_id, COUNT(*) as cnt
    FROM votes
    GROUP BY pair_id, dimension_id
) vote_counts ON vote_counts.pair_id = ip.pair_id 
                AND vote_counts.dimension_id = d.dimension_id
WHERE d.is_active = TRUE AND ip.is_active = TRUE
GROUP BY d.dimension_id, d.label;
```

### 查询特定图片对在各维度的投票数

```sql
SELECT 
    d.label as dimension,
    COUNT(v.id) as vote_count,
    CASE 
        WHEN COUNT(v.id) >= 20 THEN 'completed'
        ELSE 'in_progress'
    END as status
FROM dimensions d
LEFT JOIN votes v ON v.dimension_id = d.dimension_id 
                  AND v.pair_id = 'pair_001'
GROUP BY d.dimension_id, d.label
ORDER BY vote_count DESC;
```

## ✅ 测试场景

### 场景1: 正常投票
1. 用户进入实验
2. 看到图片对，当前投票数 5/20
3. 用户投票
4. 进度更新为 6/20

### 场景2: 达到上限
1. 图片对当前投票数 19/20
2. 用户投票
3. 进度更新为 20/20
4. 下次加载该维度时，此图片对不再出现

### 场景3: 维度完成
1. 用户对最后一个图片对投票
2. 所有图片对都达到20票
3. 显示维度完成提示
4. 自动切换到下一个维度

### 场景4: 全部完成
1. 用户完成所有维度的所有图片对
2. 显示总完成提示
3. 感谢用户参与

## 🐛 注意事项

1. **并发投票**: 
   - 可能出现短暂超过20票的情况
   - 可以在数据库层面添加唯一约束防止

2. **缓存问题**:
   - 确保前端正确刷新数据
   - API不使用缓存

3. **性能优化**:
   - 为 `votes` 表的 `(pair_id, dimension_id)` 添加联合索引
   - 考虑使用 Redis 缓存完成状态

## 📚 相关文件

- `app.py` - 后端逻辑和API
- `static/js/app.js` - 前端交互逻辑
- `templates/index.html` - 主实验页面
- `templates/admin.html` - 管理面板
- `database.sql` - 数据库结构

## 🎯 最佳实践

1. **定期检查**: 使用管理面板监控进度
2. **数据备份**: 定期备份投票数据
3. **性能监控**: 关注查询性能
4. **用户反馈**: 收集用户对进度显示的反馈

---

**更新日期**: 2025-10-29  
**版本**: 1.1.0
