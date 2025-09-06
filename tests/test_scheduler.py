import pytest
import os
import time
from unittest.mock import patch, MagicMock
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scheduler import scrape_active_products, start_scheduler, stop_scheduler

class TestScheduler:
    def test_scrape_active_products_mock(self):
        """测试调度器任务函数（使用Mock）"""
        with patch('scheduler.Product') as mock_product, \
             patch('scheduler.fetch_product') as mock_fetch, \
             patch('scheduler.Snapshot') as mock_snapshot, \
             patch('scheduler.db') as mock_db:
            
            # 模拟数据
            mock_product.query.filter_by.return_value.all.return_value = [
                MagicMock(asin='B08N5KWB9H', id=1),
                MagicMock(asin='B08N5L1W9D', id=2)
            ]
            
            mock_fetch.return_value = {
                'price': 29.99,
                'reviews': 1250,
                'bsr': 1234,
                'buybox_seller': 'Amazon'
            }
            
            # 执行任务
            scrape_active_products()
            
            # 验证调用
            assert mock_fetch.call_count == 2
            assert mock_snapshot.call_count == 2
            assert mock_db.session.add.call_count == 2
            assert mock_db.session.commit.call_count == 2

    def test_scheduler_configuration(self):
        """测试调度器配置（需在环境变量生效后重载模块）"""
        with patch.dict(os.environ, {'ENABLE_SCHEDULER': 'true', 'SCHEDULER_INTERVAL': '60'}):
            import importlib, scheduler as scheduler_module
            importlib.reload(scheduler_module)
            from scheduler import SCHEDULER_INTERVAL, MAX_RETRIES
            assert SCHEDULER_INTERVAL == 60
            assert MAX_RETRIES == 3

    def test_scheduler_disabled(self):
        """测试调度器禁用状态"""
        with patch.dict(os.environ, {'ENABLE_SCHEDULER': 'false'}):
            with patch('scheduler.scheduler') as mock_scheduler:
                start_scheduler(MagicMock())
                mock_scheduler.start.assert_not_called()
