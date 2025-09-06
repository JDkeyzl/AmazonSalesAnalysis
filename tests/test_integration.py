import pytest
import os
import time
import requests
import threading
from unittest.mock import patch
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app

class TestIntegration:
    @pytest.fixture
    def client(self):
        """创建测试客户端"""
        app.config['TESTING'] = True
        app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        with app.test_client() as client:
            with app.app_context():
                from models import db
                db.create_all()
                yield client

    def test_health_check(self, client):
        """测试健康检查端点"""
        response = client.get('/healthz')
        assert response.status_code == 200
        assert response.json == {'ok': True}

    def test_add_product_api(self, client):
        """测试添加产品API"""
        response = client.post('/api/products', 
                             json={'asin': 'B08N5KWB9H'})
        assert response.status_code == 201
        data = response.json
        assert 'id' in data

    def test_list_products_api(self, client):
        """测试产品列表API"""
        # 先添加一个产品
        client.post('/api/products', json={'asin': 'B08N5KWB9H'})
        
        # 获取产品列表
        response = client.get('/api/products')
        assert response.status_code == 200
        data = response.json
        assert len(data) == 1
        assert data[0]['asin'] == 'B08N5KWB9H'

    def test_scheduler_integration(self, client):
        """测试调度器集成"""
        with patch.dict(os.environ, {'ENABLE_SCHEDULER': 'false'}):
            # 禁用调度器进行测试
            from scheduler import start_scheduler
            start_scheduler(app)
            
            # 验证调度器未启动
            from scheduler import scheduler
            assert not scheduler.running
