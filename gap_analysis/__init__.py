"""
Ferramentas para extração e comparação de cláusulas entre normas e suas emendas.
"""

from .extractor import ClauseInfo, ImprovedPDFClauseExtractor
from .processor import EnhancedGapAnalysisProcessor
from .ai_analysis import AIAnalysisResult, AIGapAnalyzer
from .pattern_detection import AIClausePattern, AIPatternDetector
from .regex_filters import AIRegexGenerator

__all__ = [
    "ClauseInfo",
    "ImprovedPDFClauseExtractor",
    "EnhancedGapAnalysisProcessor",
    "AIAnalysisResult",
    "AIGapAnalyzer",
    "AIClausePattern",
    "AIPatternDetector",
    "AIRegexGenerator",
]
