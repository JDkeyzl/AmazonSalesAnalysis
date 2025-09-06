#!/usr/bin/env python3
"""
测试选品分析功能
"""

from services.selection_analyzer import SelectionAnalyzer
from models import Product, Snapshot, db
from app import app

def test_analysis():
    with app.app_context():
        print("=== 数据库状态检查 ===")
        products = Product.query.all()
        print(f"产品数量: {len(products)}")
        
        for p in products:
            snapshots = Snapshot.query.filter_by(product_id=p.id).all()
            print(f"ASIN {p.asin}: {len(snapshots)} 快照")
            
            if snapshots:
                print("快照详情:")
                for i, s in enumerate(snapshots):
                    print(f"  [{i+1}] price={s.price}, bsr={s.bsr}, reviews={s.reviews}")
                
                print("=== 选品分析结果 ===")
                analyzer = SelectionAnalyzer()
                result = analyzer.calculate_opportunity_score(snapshots)
                print(f"机会评分: {result['total_score']}")
                print(f"分项评分: {result['breakdown']}")
                print("洞察建议:")
                for insight in result['insights']:
                    print(f"  - {insight}")
                print("-" * 50)

if __name__ == '__main__':
    test_analysis()
