from __future__ import annotations

"""
Análise complementar com IA para classificar impacto das mudanças.
"""

import json
import logging
import os
from dataclasses import dataclass

try:
    import pandas as pd
except ImportError:  # pragma: no cover
    pd = None  # type: ignore

logger = logging.getLogger(__name__)

@dataclass
class AIAnalysisResult:
    """Resultado da análise com IA"""
    is_valid_clause: bool
    equivalence_level: str  # "Idêntica", "Similar", "Diferente", "Nova"
    change_type: str        # "Adição", "Modificação", "Remoção", "Reformulação"
    impact_level: str       # "Alto", "Médio", "Baixo"
    recommendations: str    # Texto com recomendações
    confidence: float       # 0.0 - 1.0

class AIGapAnalyzer:
    """Analisador avançado de gap com IA"""
    
    def __init__(self, model: str = "gpt-4o-mini"):
        self.model = model
        self.api_key = self._get_api_key()
        
    def _get_api_key(self) -> str:
        """Obtém a chave da API do arquivo .env"""
        try:
            # Tentar carregar do .env
            env_path = ".env"
            if os.path.exists(env_path):
                with open(env_path, 'r') as f:
                    for line in f:
                        if line.startswith('OPENAI_API_KEY='):
                            return line.split('=', 1)[1].strip()
                        elif line.startswith('ANTHROPIC_API_KEY=') and 'claude' in self.model:
                            return line.split('=', 1)[1].strip()
            
            # Fallback para variáveis de ambiente
            if 'claude' in self.model:
                return os.getenv('ANTHROPIC_API_KEY', '')
            else:
                return os.getenv('OPENAI_API_KEY', '')
                
        except Exception as e:
            logger.warning(f"Erro ao obter API key: {e}")
            return ""
    
    def analyze_clause_pair(self, clause_id: str, original_text: str, amendment_text: str) -> AIAnalysisResult:
        """Analisa um par de cláusulas com IA"""
        try:
            if not self.api_key:
                return self._fallback_analysis(clause_id, original_text, amendment_text)
            
            prompt = self._create_analysis_prompt(clause_id, original_text, amendment_text)
            
            if 'claude' in self.model:
                result = self._call_anthropic_api(prompt)
            else:
                result = self._call_openai_api(prompt)
            
            return self._parse_ai_response(result)
            
        except Exception as e:
            logger.error(f"Erro na análise com IA para {clause_id}: {e}")
            return self._fallback_analysis(clause_id, original_text, amendment_text)
    
    def _create_analysis_prompt(self, clause_id: str, original_text: str, amendment_text: str) -> str:
        """Cria prompt para análise da cláusula"""
        return f"""
Analise esta cláusula de norma técnica e sua emenda. Retorne APENAS um JSON válido com sua análise:

CLÁUSULA: {clause_id}

TEXTO ORIGINAL:
{original_text[:1000] if len(original_text) > 1000 else original_text}

TEXTO DA EMENDA:
{amendment_text[:1000] if len(amendment_text) > 1000 else amendment_text}

Retorne APENAS um JSON com esta estrutura (sem comentários ou texto extra):
{{
    "is_valid_clause": true/false,
    "equivalence_level": "Idêntica|Similar|Diferente|Nova", 
    "change_type": "Adição|Modificação|Remoção|Reformulação",
    "impact_level": "Alto|Médio|Baixo",
    "recommendations": "Texto com recomendações específicas",
    "confidence": 0.85
}}

CRITÉRIOS:
- is_valid_clause: true se for realmente uma cláusula técnica válida
- equivalence_level: grau de semelhança entre textos
- change_type: tipo de mudança identificada
- impact_level: impacto técnico/operacional
- recommendations: ações sugeridas para implementação
- confidence: sua confiança na análise (0.0-1.0)
"""
    
    def _call_openai_api(self, prompt: str) -> str:
        """Chama API da OpenAI"""
        try:
            from openai import OpenAI
            
            client = OpenAI(api_key=self.api_key)
            
            response = client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "Você é um especialista em normas técnicas. Responda APENAS com JSON válido."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,
                max_tokens=500
            )
            
            return response.choices[0].message.content.strip()
            
        except Exception as e:
            logger.error(f"Erro na API OpenAI: {e}")
            raise
    
    def _call_anthropic_api(self, prompt: str) -> str:
        """Chama API da Anthropic"""
        try:
            import anthropic
            
            client = anthropic.Anthropic(api_key=self.api_key)
            
            response = client.messages.create(
                model=self.model,
                max_tokens=500,
                temperature=0.1,
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )
            
            return response.content[0].text.strip()
            
        except Exception as e:
            logger.error(f"Erro na API Anthropic: {e}")
            raise
    
    def _parse_ai_response(self, response: str) -> AIAnalysisResult:
        """Parse da resposta da IA"""
        try:
            # Limpar possível texto extra
            response = response.strip()
            if response.startswith('```json'):
                response = response[7:]
            if response.endswith('```'):
                response = response[:-3]
            
            data = json.loads(response)
            
            return AIAnalysisResult(
                is_valid_clause=data.get('is_valid_clause', True),
                equivalence_level=data.get('equivalence_level', 'Similar'),
                change_type=data.get('change_type', 'Modificação'),
                impact_level=data.get('impact_level', 'Médio'),
                recommendations=data.get('recommendations', 'Revisar implementação'),
                confidence=float(data.get('confidence', 0.5))
            )
            
        except Exception as e:
            logger.error(f"Erro ao fazer parse da resposta IA: {e}")
            return self._fallback_analysis("", "", "")
    
    def _fallback_analysis(self, clause_id: str, original_text: str, amendment_text: str) -> AIAnalysisResult:
        """Análise fallback sem IA"""
        # Análise simples baseada em regras
        is_valid = self._is_likely_valid_clause(clause_id, amendment_text)
        
        if "❌ NÃO ENCONTRADO" in original_text:
            equivalence = "Nova"
            change_type = "Adição"
            impact = "Médio"
            recommendations = "Avaliar necessidade de implementação da nova cláusula"
        else:
            similarity = self._calculate_text_similarity(original_text, amendment_text)
            if similarity > 0.9:
                equivalence = "Idêntica"
                change_type = "Reformulação"
                impact = "Baixo"
            elif similarity > 0.7:
                equivalence = "Similar"
                change_type = "Modificação"
                impact = "Médio"
            else:
                equivalence = "Diferente"
                change_type = "Modificação"
                impact = "Alto"
            
            recommendations = f"Revisar mudanças com impacto {impact.lower()}"
        
        return AIAnalysisResult(
            is_valid_clause=is_valid,
            equivalence_level=equivalence,
            change_type=change_type,
            impact_level=impact,
            recommendations=recommendations,
            confidence=0.6
        )
    
    def _is_likely_valid_clause(self, clause_id: str, text: str) -> bool:
        """Verifica se provavelmente é uma cláusula válida"""
        # Indicadores de cláusula válida
        valid_indicators = [
            'requisito', 'especificação', 'ensaio', 'teste', 'norma',
            'equipamento', 'sistema', 'procedimento', 'método',
            'segurança', 'desempenho', 'qualidade', 'substituir',
            'adicionar', 'modificar', 'remover'
        ]
        
        # Indicadores de falso positivo
        invalid_indicators = [
            'página', 'impresso', '©', 'abnt', 'reservados',
            'gratuito', 'uso exclusivo', 'fax:', 'tel:'
        ]
        
        text_lower = text.lower()
        
        # Se tem indicadores inválidos, provavelmente é falso positivo
        if any(indicator in text_lower for indicator in invalid_indicators):
            return False
        
        # Se tem indicadores válidos ou é uma seção numerada, provavelmente é válida
        if any(indicator in text_lower for indicator in valid_indicators):
            return True
        
        # Se é uma seção numerada simples e tem texto suficiente
        import re
        if re.match(r'^\d+(\.\d+)*$', clause_id) and len(text.strip()) > 20:
            return True
        
        return len(text.strip()) > 10  # Default: se tem texto razoável
    
    def _calculate_text_similarity(self, text1: str, text2: str) -> float:
        """Calcula similaridade simples entre textos"""
        if not text1 or not text2:
            return 0.0
        
        # Similaridade baseada em palavras comuns
        words1 = set(text1.lower().split())
        words2 = set(text2.lower().split())
        
        if not words1 or not words2:
            return 0.0
        
        intersection = len(words1.intersection(words2))
        union = len(words1.union(words2))
        
        return intersection / union if union > 0 else 0.0

def enhance_dataframe_with_ai(df: pd.DataFrame, ai_model: str = "gpt-4o-mini") -> pd.DataFrame:
    """Enriquece DataFrame com análise de IA"""
    if pd is None:
        raise RuntimeError("pandas não está instalado. Execute `pip install pandas` e tente novamente.")
    logger.info(f"Iniciando análise avançada com IA ({ai_model})")
    
    analyzer = AIGapAnalyzer(ai_model)
    
    # Novas colunas
    ai_columns = {
        'Clausula_Valida': [],
        'Nivel_Equivalencia': [],
        'Tipo_Mudanca': [],
        'Nivel_Impacto': [],
        'Recomendacoes': [],
        'Confianca_IA': []
    }
    
    total_rows = len(df)
    for idx, row in df.iterrows():
        logger.info(f"Analisando cláusula {idx + 1}/{total_rows}: {row['Clausula']}")
        
        result = analyzer.analyze_clause_pair(
            clause_id=row['Clausula'],
            original_text=row['Texto_Original'],
            amendment_text=row['Texto_Emenda']
        )
        
        ai_columns['Clausula_Valida'].append("✅ Válida" if result.is_valid_clause else "❌ Falso Positivo")
        ai_columns['Nivel_Equivalencia'].append(result.equivalence_level)
        ai_columns['Tipo_Mudanca'].append(result.change_type)
        ai_columns['Nivel_Impacto'].append(result.impact_level)
        ai_columns['Recomendacoes'].append(result.recommendations)
        ai_columns['Confianca_IA'].append(f"{result.confidence:.1%}")
    
    # Adicionar colunas ao DataFrame
    for col_name, col_data in ai_columns.items():
        df[col_name] = col_data
    
    logger.info("Análise avançada com IA concluída")
    return df
