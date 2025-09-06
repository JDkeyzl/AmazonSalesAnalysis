#!/usr/bin/env python3
"""
手动测试APScheduler调度器
运行: python test_scheduler_manual.py
"""

import os
import time
import sys
from unittest.mock import patch

# 设置环境变量
os.environ['ENABLE_SCHEDULER'] = 'true'
os.environ['SCHEDULER_INTERVAL'] = '10'  # 10秒间隔用于测试
os.environ['REQ_MIN_INTERVAL'] = '1'    # 1秒节流

def test_scheduler_manual():
    """手动测试调度器"""
    print("🧪 开始测试APScheduler调度器...")
    
    # 模拟产品数据
    mock_products = [
        {'asin': 'B08N5KWB9H', 'id': 1, 'active': True},
        {'asin': 'B08N5L1W9D', 'id': 2, 'active': True}
    ]
    
    # 模拟抓取数据
    mock_scrape_data = {
        'title': 'Test Product',
        'price': 29.99,
        'reviews': 1250,
        'bsr': 1234,
        'buybox_seller': 'Amazon'
    }
    
    with patch('scheduler.Product') as mock_product_class, \
         patch('scheduler.fetch_product') as mock_fetch, \
         patch('scheduler.Snapshot') as mock_snapshot_class, \
         patch('scheduler.db') as mock_db:
        
        # 配置Mock
        mock_product_class.query.filter_by.return_value.all.return_value = [
            type('Product', (), p)() for p in mock_products
        ]
        
        mock_fetch.return_value = mock_scrape_data
        mock_snapshot = MagicMock()
        mock_snapshot_class.return_value = mock_snapshot
        
        # 导入并启动调度器
        from scheduler import start_scheduler, scrape_active_products
        from app import app
        
        print("✅ 调度器配置完成")
        
        # 测试单次执行
        print("🔄 执行单次抓取任务...")
        scrape_active_products()
        print("✅ 单次抓取完成")
        
        # 验证调用
        assert mock_fetch.call_count == 2, f"期望调用2次，实际{mock_fetch.call_count}次"
        assert mock_db.session.add.call_count == 2, f"期望添加2个快照，实际{mock_db.session.add.call_count}个"
        assert mock_db.session.commit.call_count == 2, f"期望提交2次，实际{mock_db.session.commit.call_count}次"
        
        print("✅ 所有验证通过！")
        
        # 测试调度器启动
        print("🔄 启动调度器...")
        start_scheduler(app)
        
        # 等待一段时间观察调度器运行
        print("⏰ 等待30秒观察调度器运行...")
        time.sleep(30)
        
        print("✅ 调度器测试完成！")

if __name__ == '__main__':
    test_scheduler_manual()
