// 全局变量
let dimensions = [];
let currentDimension = 'unique';
let currentPair = null;
let currentQuestion = 0;
let totalQuestions = 5;
let selectedChoice = null;

// 页面加载时初始化
document.addEventListener('DOMContentLoaded', function() {
    initApp();
});

// 根据屏幕尺寸更新箭头方向（大屏：← →；小屏：↑ ↓）
function updateArrowIcons() {
    const isSmall = window.matchMedia('(max-width: 768px)').matches;
    const leftBtn = document.getElementById('choice1');
    const rightBtn = document.getElementById('choice2');
    if (!leftBtn || !rightBtn) return;
    leftBtn.textContent = isSmall ? '↑' : '←';
    rightBtn.textContent = isSmall ? '↓' : '→';
}

// 初始化应用
async function initApp() {
    try {
        console.log('=== 开始初始化应用 ===');
        
        // 先加载维度
        await loadDimensions();
        console.log('维度加载完成，当前维度:', currentDimension);
        
        // 确保标题已更新
        updateQuestionText();

        // 初始化箭头方向（根据屏幕尺寸）
        updateArrowIcons();
        window.addEventListener('resize', updateArrowIcons);
        
        // 加载全站统计
        await loadSiteStats();

        // 然后加载图片对
        await loadImagePair();
        
        // 更新进度指示器
        updateProgressIndicators();
        
        console.log('=== 应用初始化完成 ===');
    } catch (error) {
        console.error('初始化失败:', error);
        alert('加载失败，请刷新页面重试: ' + error.message);
    }
}

// 加载全站统计（总人数、总次数）
async function loadSiteStats() {
    try {
        const resp = await fetch('/api/statistics');
        if (!resp.ok) return;
        const result = await resp.json();
        if (!result.success) return;
        const { total_votes, total_users } = result.data || {};
        const now = new Date();
        const pad = (n) => n.toString().padStart(2, '0');
        const ts = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())} ${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())}`;
        const peopleText = (typeof total_users === 'number') ? `${total_users}` : '0';
        const votesText = (typeof total_votes === 'number') ? `${total_votes}` : '0';
        const text = `截止 ${ts} 共有${peopleText}人参与评价， 累计评价${votesText}次`;
        const el = document.getElementById('siteStatsText');
        if (el) el.textContent = text;
    } catch (e) {
        console.warn('加载全站统计失败:', e);
    }
}

// 加载所有维度
async function loadDimensions() {
    try {
        console.log('开始请求 /api/dimensions');
        const response = await fetch('/api/dimensions');
        
        console.log('响应状态:', response.status, response.statusText);
        
        if (!response.ok) {
            // 尝试获取详细的错误信息
            let errorText = '';
            try {
                const errorResult = await response.json();
                errorText = errorResult.error || errorResult.message || '未知错误';
                console.error('API返回的错误信息:', errorResult);
            } catch (e) {
                errorText = await response.text();
                console.error('错误响应文本:', errorText);
            }
            throw new Error(`HTTP错误 ${response.status}: ${errorText || response.statusText}`);
        }
        
        const result = await response.json();
        console.log('维度API返回:', result);
        
        if (result.success) {
            dimensions = result.data;
            console.log('解析后的维度数组:', dimensions);
            
            if (!dimensions || dimensions.length === 0) {
                throw new Error('维度数据为空');
            }
            
            renderDropdownMenu();
            
            // 设置默认维度
            if (dimensions.length > 0) {
                // 优先使用后端注入的初始维度ID
                const injected = (window.initialDimensionId || '').trim();
                const found = injected ? dimensions.find(d => d.dimension_id === injected) : null;
                currentDimension = found ? found.dimension_id : dimensions[0].dimension_id;
                console.log('设置默认维度:', currentDimension, '来自注入:', injected);
                updateQuestionText();
            } else {
                throw new Error('没有可用的维度');
            }
        } else {
            throw new Error(result.error || result.message || '获取维度失败');
        }
    } catch (error) {
        console.error('加载维度失败:', error);
        alert('加载维度失败: ' + error.message + '\n\n请检查：\n1. MySQL数据库是否启动\n2. 数据库连接配置是否正确\n3. dimensions表是否存在');
        throw error;
    }
}

// 渲染下拉菜单
async function renderDropdownMenu() {
    const dropdownMenu = document.getElementById('dropdownMenu');
    dropdownMenu.innerHTML = '<div style="text-align: center; padding: 20px;">加载中...</div>';
    
    try {
        // 获取各维度的完成进度
        const response = await fetch('/api/dimension-progress');
        const result = await response.json();
        
        let dimensionProgress = {};
        if (result.success && result.data.dimensions) {
            result.data.dimensions.forEach(dim => {
                dimensionProgress[dim.dimension_id] = dim;
            });
        }
        
        dropdownMenu.innerHTML = '';
        
        dimensions.forEach(dim => {
            const progress = dimensionProgress[dim.dimension_id];
            const item = document.createElement('div');
            item.className = 'dropdown-item';
            if (dim.dimension_id === currentDimension) {
                item.classList.add('active');
            }
            
            let progressHtml = '';
            if (progress) {
                const isComplete = progress.completion_rate >= 100;
                progressHtml = `
                    <div style="margin-top: 4px; font-size: 11px; color: ${isComplete ? '#10b981' : '#94a3b8'};">
                        ${progress.completed_pairs}/${progress.total_pairs} 图片对已完成 
                        ${isComplete ? '✓' : `(${progress.completion_rate}%)`}
                    </div>
                `;
            }
            
            // 显示中文标签（label字段已经包含中文）
            const displayLabel = dim.label || dim.description || '未知维度';
            item.innerHTML = `
                <div class="dropdown-item-label">${displayLabel}</div>
                ${progressHtml}
            `;
            
            item.onclick = () => selectDimension(dim.dimension_id);
            dropdownMenu.appendChild(item);
        });
    } catch (error) {
        console.error('加载维度进度失败:', error);
        // 即使获取进度失败，也显示基本的维度列表
        dropdownMenu.innerHTML = '';
        dimensions.forEach(dim => {
            const item = document.createElement('div');
            item.className = 'dropdown-item';
            if (dim.dimension_id === currentDimension) {
                item.classList.add('active');
            }
            
            // 显示中文标签（label字段已经包含中文）
            const displayLabel = dim.label || dim.description || '未知维度';
            item.innerHTML = `
                <div class="dropdown-item-label">${displayLabel}</div>
            `;
            
            item.onclick = () => selectDimension(dim.dimension_id);
            dropdownMenu.appendChild(item);
        });
    }
}

// 选择维度
async function selectDimension(dimensionId) {
    console.log('选择维度:', dimensionId);
    currentDimension = dimensionId;
    currentQuestion = 0;
    updateQuestionText();  // 立即更新标题
    toggleDropdown();
    await loadImagePair();
    updateProgressIndicators();
}

// 更新问题文本
function updateQuestionText() {
    console.log('=== updateQuestionText 调用 ===');
    console.log('  - dimensions数组长度:', dimensions ? dimensions.length : 'null');
    console.log('  - currentDimension:', currentDimension);
    console.log('  - dimensions内容:', dimensions);
    
    const questionElement = document.getElementById('questionText');
    if (!questionElement) {
        console.error('✗ 找不到 questionText 元素');
        return;
    }
    
    if (!dimensions || dimensions.length === 0) {
        console.warn('⚠ dimensions数组为空，保持"加载中..."');
        questionElement.textContent = '加载中...';
        return;
    }
    
    const dimension = dimensions.find(d => d.dimension_id === currentDimension);
    console.log('找到的维度:', dimension);
    
    if (dimension) {
        const labelText = dimension.label || dimension.description || '未知问题';
        questionElement.textContent = labelText;
        console.log('✓ 标题已更新为:', labelText);
    } else {
        console.warn('⚠ 未找到当前维度:', currentDimension, '使用第一个维度');
        if (dimensions.length > 0) {
            const firstDim = dimensions[0];
            const labelText = firstDim.label || firstDim.description || '未知问题';
            questionElement.textContent = labelText;
            console.log('✓ 使用第一个维度标题:', labelText);
        } else {
            questionElement.textContent = '加载中...';
        }
    }
}

// 切换下拉菜单
function toggleDropdown() {
    const dropdown = document.getElementById('dropdownMenu');
    const icon = document.getElementById('dropdownIcon');
    
    dropdown.classList.toggle('show');
    icon.classList.toggle('open');
}

// 点击外部关闭下拉菜单
document.addEventListener('click', function(event) {
    const dropdown = document.getElementById('dropdownMenu');
    const dropdownContainer = document.querySelector('.question-dropdown');
    
    if (dropdown && dropdownContainer && !dropdownContainer.contains(event.target) && !dropdown.contains(event.target)) {
        dropdown.classList.remove('show');
        document.getElementById('dropdownIcon').classList.remove('open');
    }
});

// 加载图片对
async function loadImagePair() {
    try {
        console.log('正在加载图片对，维度:', currentDimension);
        const url = `/api/image-pair?dimension_id=${currentDimension}`;
        console.log('请求URL:', url);
        
        const response = await fetch(url);
        console.log('响应状态:', response.status, response.statusText);
        
        if (!response.ok) {
            const errorText = await response.text();
            console.error('HTTP错误响应:', errorText);
            throw new Error(`HTTP错误: ${response.status} - ${errorText}`);
        }
        
        const result = await response.json();
        console.log('API返回结果:', result);
        
        if (result.success) {
            currentPair = result.data;
            console.log('当前图片对数据:', currentPair);
            
            if (!currentPair) {
                throw new Error('返回的图片对数据为空');
            }
            
            if (!currentPair.image1_url || !currentPair.image2_url) {
                console.error('图片URL缺失:', currentPair);
                throw new Error('图片URL缺失');
            }
            
            displayImages();
            updateProgress();
            updateVoteProgress();
            resetSelection();
        } else {
            console.error('加载图片对失败:', result.error, result.message);
            // 如果当前维度已完成所有图片对
            if (result.error === 'dimension_complete') {
                showDimensionCompleteModal();
            } else {
                const errorMsg = result.message || result.error || '暂无可用的图片对';
                alert('加载图片对失败: ' + errorMsg);
            }
            // 设置currentPair为null，这样后续操作会显示错误提示
            currentPair = null;
        }
    } catch (error) {
        console.error('加载图片对失败:', error);
        alert('加载图片失败: ' + error.message);
        currentPair = null;  // 确保currentPair为null
        throw error;
    }
}

// 更新投票进度显示
function updateVoteProgress() {
    if (!currentPair) return;
    
    const voteProgress = document.getElementById('voteProgress');
    if (!voteProgress) return;
    const voteCount = currentPair.vote_count || 0;
    const percentage = (voteCount / 20) * 100;
    
    voteProgress.innerHTML = `
        <div class="progress-bar">
            <div class="progress-bar-fill" style="width: ${percentage}%"></div>
        </div>
        <div class="progress-text">
            当前图片对已收集: <span class="current">${voteCount}/20</span> 票
            ${voteCount >= 20 ? '<span style="color: #10b981; font-weight: 600;"> ✓ 已完成</span>' : ''}
        </div>
    `;
}

// 显示图片
function displayImages() {
    if (!currentPair) {
        console.error('currentPair 为空，无法显示图片');
        return;
    }
    
    const image1 = document.getElementById('image1');
    const image2 = document.getElementById('image2');
    
    if (!image1 || !image2) {
        console.error('找不到图片元素');
        return;
    }
    
    // 获取图片URL
    const url1 = currentPair.image1_url;
    const url2 = currentPair.image2_url;
    
    console.log('准备加载图片:', { 
        url1, 
        url2, 
        pair_id: currentPair.pair_id,
        full_data: currentPair
    });
    
    // 确保URL不是空的
    if (!url1 || !url2) {
        console.error('图片URL为空:', { url1, url2 });
        alert('图片URL为空，请刷新页面重试');
        return;
    }
    
    // 设置图片源
    image1.src = url1;
    image2.src = url2;
    
    console.log('图片src已设置:', {
        image1_src: image1.src,
        image2_src: image2.src
    });
    
    // 添加加载动画和错误处理
    [image1, image2].forEach((img, index) => {
        img.style.opacity = '0';
        
        img.onload = function() {
            img.style.transition = 'opacity 0.3s ease';
            img.style.opacity = '1';
            console.log(`✓ 图片${index + 1}加载成功:`, img.src);
        };
        
        img.onerror = function() {
            console.error(`✗ 图片${index + 1}加载失败:`, img.src);
            console.error('完整URL:', img.src);
            img.style.opacity = '1';
            img.alt = '图片加载失败';
            // 显示占位符
            img.src = 'data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMjAwIiBoZWlnaHQ9IjIwMCIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj48cmVjdCB3aWR0aD0iMTAwJSIgaGVpZ2h0PSIxMDAlIiBmaWxsPSIjZGRkIi8+PHRleHQgeD0iNTAlIiB5PSI1MCUiIGZvbnQtZmFtaWx5PSJBcmlhbCIgZm9udC1zaXplPSIxNCIgZmlsbD0iIzk5OSIgdGV4dC1hbmNob3I9Im1pZGRsZSIgZHk9Ii4zZW0iPuaXoOazleWKoOi9veWbvueJhzwvdGV4dD48L3N2Zz4=';
        };
    });
}

// 选择答案
async function selectChoice(choice) {
    if (selectedChoice) return; // 防止重复点击
    
    // 检查是否有可用的图片对
    if (!currentPair || !currentPair.pair_id) {
        alert('当前没有可用的图片对，请刷新页面重试');
        return;
    }
    
    selectedChoice = choice;
    
    // 高亮选中的按钮
    const buttons = document.querySelectorAll('.choice-btn-arrow, .equal-btn');
    buttons.forEach(btn => btn.classList.remove('selected'));
    
    // 高亮选中的图片容器
    const imageContainers = document.querySelectorAll('.clickable-image');
    imageContainers.forEach(container => container.classList.remove('image-selected'));
    
    if (choice === 'equal') {
        document.getElementById('choiceEqual').classList.add('selected');
    } else {
        document.getElementById(`choice${choice}`).classList.add('selected');
        // 高亮对应的图片容器
        const selectedImage = document.getElementById(`image${choice}`).closest('.image-container');
        if (selectedImage) {
            selectedImage.classList.add('image-selected');
        }
    }
    
    // 提交投票
    try {
        await submitVote(choice);
        // 投票成功后刷新全站统计
        loadSiteStats();
        
        // 延迟后加载下一题
        setTimeout(async () => {
            currentQuestion++;
            
            if (currentQuestion < totalQuestions) {
                await loadImagePair();
                updateProgressIndicators();
            } else {
                // 完成所有问题
                showCompletionModal();
            }
        }, 500);
        
    } catch (error) {
        console.error('提交投票失败:', error);
        alert('提交失败：' + (error.message || '请重试'));
        resetSelection();
    }
}

// 提交投票
async function submitVote(choice) {
    if (!currentPair || !currentPair.pair_id) {
        throw new Error('当前没有可用的图片对，请刷新页面重试');
    }
    
    const response = await fetch('/api/vote', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify({
            pair_id: currentPair.pair_id,
            dimension_id: currentDimension,
            choice: choice.toString()
        })
    });
    
    const result = await response.json();
    if (!result.success) {
        throw new Error(result.error);
    }
}

// 报告不良图片
async function reportImage(imageNumber) {
    if (!currentPair) {
        alert('当前没有图片对');
        return;
    }
    
    const confirmed = confirm(`确定要报告图片 ${imageNumber} 吗？`);
    if (!confirmed) return;
    
    try {
        console.log('报告图片:', { pair_id: currentPair.pair_id, image_number: imageNumber });
        const response = await fetch('/api/report', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                pair_id: currentPair.pair_id,
                image_number: imageNumber
            })
        });
        
        const result = await response.json();
        console.log('报告结果:', result);
        if (result.success) {
            alert('感谢您的反馈！');
        } else {
            alert('报告失败：' + (result.error || '未知错误'));
        }
    } catch (error) {
        console.error('报告失败:', error);
        alert('报告失败，请重试：' + error.message);
    }
}

// 重置选择
function resetSelection() {
    selectedChoice = null;
    const buttons = document.querySelectorAll('.choice-btn-arrow, .equal-btn');
    buttons.forEach(btn => btn.classList.remove('selected'));
    
    // 移除图片容器的选中状态
    const imageContainers = document.querySelectorAll('.clickable-image');
    imageContainers.forEach(container => container.classList.remove('image-selected'));
}

// 更新进度
function updateProgress() {
    const el = document.getElementById('progressText');
    if (el) {
        el.textContent = `问题 ${currentQuestion + 1} / ${totalQuestions}`;
    }
}

// 更新进度指示器
function updateProgressIndicators() {
    const container = document.getElementById('progressIndicators');
    container.innerHTML = '';
    
    for (let i = 0; i < totalQuestions; i++) {
        const indicator = document.createElement('div');
        indicator.className = 'indicator';
        
        if (i === currentQuestion) {
            indicator.classList.add('current');
        } else if (i < currentQuestion) {
            indicator.classList.add('completed');
        }
        
        container.appendChild(indicator);
    }
}

// 显示完成模态框
function showCompletionModal() {
    const modal = document.getElementById('completionModal');
    modal.classList.add('show');
}

// 显示维度完成模态框
function showDimensionCompleteModal() {
    const dimension = dimensions.find(d => d.dimension_id === currentDimension);
    const modal = document.getElementById('completionModal');
    const modalContent = modal.querySelector('.modal-content');
    
    modalContent.innerHTML = `
        <h2>🎉 维度完成！</h2>
        <p>您已完成 <strong>"${dimension.label}"</strong> 维度的所有图片评估。</p>
        <p>所有图片对在此维度都已收集到20次投票！</p>
        <button class="modal-btn" onclick="switchToNextDimension()">切换到下一个维度</button>
    `;
    
    modal.classList.add('show');
}

// 切换到下一个维度
async function switchToNextDimension() {
    closeModal();
    
    // 找到下一个未完成的维度
    const currentIndex = dimensions.findIndex(d => d.dimension_id === currentDimension);
    
    // 尝试切换到下一个维度
    for (let i = 1; i < dimensions.length; i++) {
        const nextIndex = (currentIndex + i) % dimensions.length;
        const nextDimension = dimensions[nextIndex];
        
        // 尝试加载该维度的图片对
        currentDimension = nextDimension.dimension_id;
        updateQuestionText();
        renderDropdownMenu();
        
        try {
            const response = await fetch(`/api/image-pair?dimension_id=${currentDimension}`);
            const result = await response.json();
            
            if (result.success) {
                // 找到了可用的维度
                currentQuestion = 0;
                await loadImagePair();
                updateProgressIndicators();
                return;
            }
        } catch (error) {
            console.error('加载维度失败:', error);
        }
    }
    
    // 如果所有维度都完成了
    alert('🎊 恭喜！您已完成所有维度的图片评估！感谢您的参与！');
}

// 关闭模态框
function closeModal() {
    const modal = document.getElementById('completionModal');
    modal.classList.remove('show');
    
    // 重置到下一个维度或第一个维度
    const currentIndex = dimensions.findIndex(d => d.dimension_id === currentDimension);
    const nextIndex = (currentIndex + 1) % dimensions.length;
    const nextDimension = dimensions[nextIndex];
    
    selectDimension(nextDimension.dimension_id);
}

// 防止图片拖拽
document.addEventListener('DOMContentLoaded', function() {
    const images = document.querySelectorAll('img');
    images.forEach(img => {
        img.addEventListener('dragstart', (e) => e.preventDefault());
    });
});
