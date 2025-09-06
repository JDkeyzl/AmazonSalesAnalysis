#!/usr/bin/env python3
"""
添加符合真实场景的Mock数据用于UI演示
"""

from datetime import datetime, timedelta
from app import app
from models import db, Product, Snapshot

def add_realistic_mock_data():
    with app.app_context():
        # 清理现有数据
        db.session.query(Snapshot).delete()
        db.session.query(Product).delete()
        
        # 添加3个不同类型的产品
        products = [
            # 1. 热门电子产品 - 高价值，竞争激烈
            Product(
                asin='B08N5KWBEH', 
                title='Echo Dot (5th Gen) Smart speaker with Alexa',
                marketplace='US',
                active=True
            ),
            # 2. 中等热度家居用品 - 平衡机会
            Product(
                asin='B07XJ8C8F5', 
                title='LED Strip Lights 50ft RGB Color Changing',
                marketplace='US', 
                active=True
            ),
            # 3. 细分市场工具 - 低竞争
            Product(
                asin='B09KXQJ7M2',
                title='Precision Screwdriver Set for Electronics Repair',
                marketplace='US',
                active=True
            )
        ]
        
        db.session.add_all(products)
        db.session.commit()
        
        # 为每个产品添加30天的历史快照数据
        base_time = datetime.utcnow() - timedelta(days=30)
        
        # 产品1: Echo Dot - 热门但趋势下滑
        echo_snapshots = []
        for day in range(30):
            ts = base_time + timedelta(days=day)
            # 价格稳定，BSR略有上升(变差)，评论持续增长
            price = 49.99 + (day % 3 - 1) * 2  # 48-52价格波动
            bsr = 800 + day * 50  # BSR从800升到2300(排名下降)
            reviews = 45000 + day * 120  # 评论稳定增长
            
            echo_snapshots.append(Snapshot(
                product_id=1,
                ts=ts,
                price=price,
                reviews=reviews,
                bsr=bsr,
                est_daily_sales=50 - day * 1.5,  # 销量下降
                est_monthly_sales=(50 - day * 1.5) * 30,
                buybox_seller='Amazon.com'
            ))
        
        # 产品2: LED灯带 - 上升趋势，机会较好
        led_snapshots = []
        for day in range(30):
            ts = base_time + timedelta(days=day)
            # 价格小幅下降，BSR改善，评论增长
            price = 25.99 - day * 0.3  # 价格从26降到17
            bsr = 15000 - day * 300  # BSR从15000降到6000(排名上升)
            reviews = 2800 + day * 45  # 评论增长
            
            led_snapshots.append(Snapshot(
                product_id=2,
                ts=ts,
                price=price,
                reviews=reviews,
                bsr=bsr,
                est_daily_sales=5 + day * 0.2,  # 销量上升
                est_monthly_sales=(5 + day * 0.2) * 30,
                buybox_seller='GOVEE Direct'
            ))
        
        # 产品3: 螺丝刀套装 - 细分市场，稳定
        tool_snapshots = []
        for day in range(30):
            ts = base_time + timedelta(days=day)
            # 价格稳定，BSR稳定，评论缓慢增长
            price = 15.99 + (day % 7 - 3) * 0.5  # 小幅波动
            bsr = 45000 + (day % 10 - 5) * 2000  # BSR在43k-47k波动
            reviews = 890 + day * 8  # 缓慢增长
            
            tool_snapshots.append(Snapshot(
                product_id=3,
                ts=ts,
                price=price,
                reviews=reviews,
                bsr=bsr,
                est_daily_sales=1.2,  # 稳定销量
                est_monthly_sales=36,
                buybox_seller='IFIXIT'
            ))
        
        # 批量插入快照
        all_snapshots = echo_snapshots + led_snapshots + tool_snapshots
        db.session.add_all(all_snapshots)
        db.session.commit()
        
        print(f"✅ 成功添加 {len(products)} 个产品")
        print(f"✅ 成功添加 {len(all_snapshots)} 个快照")
        print("\n产品概览:")
        print("1. Echo Dot - 热门产品，趋势下滑，高竞争")
        print("2. LED灯带 - 上升趋势，价格优化，机会较好") 
        print("3. 螺丝刀套装 - 细分市场，稳定表现，低竞争")
        print("\n现在可以访问Dashboard查看选品分析效果！")

if __name__ == '__main__':
    add_realistic_mock_data()
