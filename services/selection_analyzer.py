"""
选品分析引擎 - 基于现有数据进行智能分析
"""
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from models import Snapshot

class SelectionAnalyzer:
    """选品机会分析器"""
    
    def __init__(self):
        self.weights = {
            'price_stability': 0.25,
            'bsr_trend': 0.30, 
            'review_growth': 0.20,
            'sales_potential': 0.25
        }
    
    def calculate_opportunity_score(self, snapshots: List[Snapshot]) -> Dict:
        """计算选品机会评分 (0-100)"""
        if not snapshots:
            return {'score': 0, 'reason': '暂无数据'}
        
        # 按时间排序
        snapshots = sorted(snapshots, key=lambda x: x.ts)
        
        scores = {}
        
        # 1. 价格稳定性分析 (25%)
        scores['price_stability'] = self._analyze_price_stability(snapshots)
        
        # 2. BSR趋势分析 (30%)
        scores['bsr_trend'] = self._analyze_bsr_trend(snapshots)
        
        # 3. 评论增长率 (20%)
        scores['review_growth'] = self._analyze_review_growth(snapshots)
        
        # 4. 销量潜力 (25%)
        scores['sales_potential'] = self._analyze_sales_potential(snapshots)
        
        # 计算加权总分
        valid_scores = {k: v for k, v in scores.items() if v is not None}
        if not valid_scores:
            total_score = 0
        else:
            # 重新归一化权重
            total_weight = sum(self.weights[k] for k in valid_scores.keys())
            total_score = sum(
                scores[key] * (self.weights[key] / total_weight)
                for key in valid_scores
            )
        
        return {
            'total_score': round(total_score, 1),
            'breakdown': scores,
            'insights': self._generate_insights(snapshots, scores)
        }
    
    def _analyze_price_stability(self, snapshots: List[Snapshot]) -> Optional[float]:
        """分析价格稳定性 - 稳定的价格更有利于选品"""
        prices = [s.price for s in snapshots if s.price is not None]
        if len(prices) < 2:
            return 50.0 if len(prices) == 1 else None  # 单个价格给中性分
        
        # 计算价格变异系数
        try:
            mean_price = sum(prices) / len(prices)
            variance = sum((p - mean_price) ** 2 for p in prices) / len(prices)
            std_dev = variance ** 0.5
            price_cv = std_dev / mean_price if mean_price > 0 else 1
            
            # 转换为0-100分数 (变异系数越小分数越高)
            stability_score = max(0, 100 * (1 - min(price_cv, 1)))
            return stability_score
        except Exception:
            return 50.0
    
    def _analyze_bsr_trend(self, snapshots: List[Snapshot]) -> Optional[float]:
        """分析BSR趋势 - BSR下降(排名提升)是好信号"""
        bsrs = [(s.ts, s.bsr) for s in snapshots if s.bsr is not None]
        if len(bsrs) < 2:
            return None
        
        # 计算BSR变化趋势
        x = np.arange(len(bsrs))
        y = [bsr[1] for bsr in bsrs]
        
        # 线性回归斜率
        slope = np.polyfit(x, y, 1)[0]
        
        # BSR下降(负斜率)是好事，转换为正分数
        if slope < 0:  # 排名提升
            trend_score = min(100, abs(slope) / max(y) * 1000)
        else:  # 排名下降
            trend_score = max(0, 50 - slope / max(y) * 1000)
        
        return trend_score
    
    def _analyze_review_growth(self, snapshots: List[Snapshot]) -> Optional[float]:
        """分析评论增长率 - 持续增长的评论表示产品活跃"""
        reviews = [(s.ts, s.reviews) for s in snapshots if s.reviews is not None]
        if len(reviews) < 2:
            return None
        
        # 计算评论增长率
        first_review = reviews[0][1]
        last_review = reviews[-1][1]
        days_diff = (reviews[-1][0] - reviews[0][0]).days
        
        if days_diff == 0 or first_review == 0:
            return 50  # 中性分数
        
        # 日均增长率
        daily_growth = (last_review - first_review) / days_diff / first_review
        
        # 转换为0-100分数
        growth_score = min(100, max(0, 50 + daily_growth * 1000))
        return growth_score
    
    def _analyze_sales_potential(self, snapshots: List[Snapshot]) -> Optional[float]:
        """分析销量潜力 - 基于BSR和估算销量"""
        latest = snapshots[-1] if snapshots else None
        if not latest or not latest.bsr:
            return None
        
        bsr = latest.bsr
        est_sales = latest.est_daily_sales or 0
        
        # BSR越小，销量潜力越大
        bsr_score = 100 - min(100, bsr / 1000)  # BSR 100k对应0分
        
        # 估算销量分数
        sales_score = min(100, est_sales * 2)  # 50单/天对应100分
        
        # 综合评分
        potential_score = (bsr_score + sales_score) / 2
        return potential_score
    
    def _generate_insights(self, snapshots: List[Snapshot], scores: Dict) -> List[str]:
        """生成选品洞察建议"""
        insights = []
        latest = snapshots[-1] if snapshots else None
        
        if not latest:
            return ["暂无数据，无法分析"]
        
        # 检查是否有有效数据
        has_price = latest.price is not None
        has_bsr = latest.bsr is not None
        has_reviews = latest.reviews is not None
        
        if not any([has_price, has_bsr, has_reviews]):
            return ["数据解析失败，可能被反爬拦截。建议：1)配置代理 2)降低抓取频率 3)更换ASIN测试"]
        
        # 价格分析
        if latest.price:
            if latest.price < 15:
                insights.append("💰 低价产品 - 利润空间有限，但易于测试")
            elif 15 <= latest.price < 50:
                insights.append("💵 中价区间 - 平衡点较好，适合新手")
            else:
                insights.append("💎 高价产品 - 利润潜力大，需要更多资金")
        
        # BSR分析
        if latest.bsr:
            if latest.bsr < 1000:
                insights.append("🔥 超热门 - 竞争激烈，需要强运营能力")
            elif 1000 <= latest.bsr < 10000:
                insights.append("⭐ 中等热度 - 有机会突围，值得考虑")
            elif 10000 <= latest.bsr < 100000:
                insights.append("💡 细分市场 - 竞争较小，适合深耕")
            else:
                insights.append("📉 冷门产品 - 需求有限，谨慎选择")
        
        # 趋势分析
        bsr_trend = scores.get('bsr_trend', 0)
        if bsr_trend and bsr_trend > 70:
            insights.append("📈 排名快速上升 - 产品势头良好")
        elif bsr_trend and bsr_trend < 30:
            insights.append("📉 排名下滑 - 需要关注产品状态")
        
        # 评论分析
        if latest.reviews:
            if latest.reviews < 50:
                insights.append("🆕 评论较少 - 新品或小众产品")
            elif 50 <= latest.reviews < 500:
                insights.append("👥 评论适中 - 有一定用户基础")
            else:
                insights.append("🌟 评论丰富 - 成熟产品，竞争激烈")
        
        return insights
    
    def get_competitive_analysis(self, target_asin: str, competitor_asins: List[str]) -> Dict:
        """竞品对比分析"""
        # TODO: 实现竞品对比逻辑
        pass
    
    def predict_trend(self, snapshots: List[Snapshot], days_ahead: int = 30) -> Dict:
        """简单趋势预测"""
        if len(snapshots) < 3:
            return {'prediction': 'insufficient_data'}
        
        # 基于历史数据的简单线性预测
        # TODO: 可以升级为更复杂的机器学习模型
        pass
