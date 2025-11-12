"""
Identificação de padrões de cláusulas usando modelos de linguagem.
"""

from dataclasses import dataclass
import json
import logging
import os
import re
from typing import List, Optional, Set

try:
    import fitz  # PyMuPDF
except ImportError:  # pragma: no cover
    fitz = None  # type: ignore

from .processor import EnhancedGapAnalysisProcessor

logger = logging.getLogger(__name__)

@dataclass
class AIClausePattern:
    """Padrão de cláusula detectado pela IA"""
    pattern: str
    type: str
    examples: List[str]
    confidence: float

class AIPatternDetector:
    """Detector de padrões de cláusulas usando IA"""
    
    def __init__(self, model: str = "gpt-4o-mini"):
        self.model = model
        self.api_key = self._get_api_key()
    
    def _get_api_key(self) -> str:
        """Obtém a chave da API do arquivo .env"""
        try:
            env_path = ".env"
            if os.path.exists(env_path):
                with open(env_path, 'r') as f:
                    for line in f:
                        if line.startswith('OPENAI_API_KEY='):
                            return line.split('=', 1)[1].strip()
                        elif line.startswith('ANTHROPIC_API_KEY=') and 'claude' in self.model:
                            return line.split('=', 1)[1].strip()
            
            if 'claude' in self.model:
                return os.getenv('ANTHROPIC_API_KEY', '')
            else:
                return os.getenv('OPENAI_API_KEY', '')
                
        except Exception as e:
            logger.warning(f"Erro ao obter API key: {e}")
            return ""
    
    def extract_patterns_from_text(self, pdf_text: str) -> List[AIClausePattern]:
        """Extrai padrões de cláusulas do texto do PDF usando IA"""
        try:
            if not self.api_key:
                logger.warning("API key não disponível, usando padrões fallback")
                return self._get_fallback_patterns()
            
            # Pegar amostra do texto (primeiras 5000 chars para análise)
            sample_text = pdf_text[:5000]
            
            prompt = self._create_pattern_detection_prompt(sample_text)
            
            if 'claude' in self.model:
                response = self._call_anthropic_api(prompt)
            else:
                response = self._call_openai_api(prompt)
            
            return self._parse_pattern_response(response)
            
        except Exception as e:
            logger.error(f"Erro na detecção de padrões com IA: {e}")
            return self._get_fallback_patterns()
    
    def _create_pattern_detection_prompt(self, sample_text: str) -> str:
        """Cria prompt para detecção de padrões"""
        return f"""
Analise este texto de norma técnica e identifique os padrões de numeração de cláusulas. 
Retorne APENAS um JSON válido com os padrões encontrados:

TEXTO PARA ANÁLISE:
{sample_text}

Identifique padrões como:
- Seções numeradas (ex: 6.2, 201.3.202, 105.1)
- Figuras (ex: Figura 1, Figura 201.110)
- Tabelas (ex: Tabela 3, Tabela G.1)
- Subseções (ex: Subseção 201.8.3)
- Anexos (ex: Anexo AA, Anexo B)
- Outros padrões específicos

Retorne APENAS um JSON com esta estrutura:
{{
    "patterns": [
        {{
            "pattern": "regex_pattern_here",
            "type": "section|figure|table|subsection|annex|special",
            "examples": ["exemplo1", "exemplo2", "exemplo3"],
            "confidence": 0.95
        }}
    ]
}}

IMPORTANTE: 
- Use regex válidos que capturem os padrões identificados
- Inclua 2-3 exemplos reais encontrados no texto
- Confidence entre 0.0 e 1.0
- Foque nos padrões mais frequentes e consistentes
"""
    
    def _call_openai_api(self, prompt: str) -> str:
        """Chama API da OpenAI"""
        try:
            from openai import OpenAI
            
            client = OpenAI(api_key=self.api_key)
            
            response = client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "Você é um especialista em análise de documentos técnicos. Responda APENAS com JSON válido."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,
                max_tokens=1000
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
                max_tokens=1000,
                temperature=0.1,
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )
            
            return response.content[0].text.strip()
            
        except Exception as e:
            logger.error(f"Erro na API Anthropic: {e}")
            raise
    
    def _parse_pattern_response(self, response: str) -> List[AIClausePattern]:
        """Parse da resposta da IA"""
        try:
            # Limpar possível texto extra
            response = response.strip()
            if response.startswith('```json'):
                response = response[7:]
            if response.endswith('```'):
                response = response[:-3]
            
            data = json.loads(response)
            patterns = []
            
            for pattern_data in data.get('patterns', []):
                pattern = AIClausePattern(
                    pattern=pattern_data.get('pattern', ''),
                    type=pattern_data.get('type', 'section'),
                    examples=pattern_data.get('examples', []),
                    confidence=float(pattern_data.get('confidence', 0.5))
                )
                patterns.append(pattern)
            
            return patterns
            
        except Exception as e:
            logger.error(f"Erro ao fazer parse dos padrões: {e}")
            return self._get_fallback_patterns()
    
    def _get_fallback_patterns(self) -> List[AIClausePattern]:
        """Padrões fallback caso IA não funcione"""
        return [
            AIClausePattern(
                pattern=r'(\d+(?:\.\d+){1,5})\s*[–\-—*]\s*([A-Z][^\n\r]{5,100})',
                type='section',
                examples=['6.2 – Requisitos', '201.3 – Definições'],
                confidence=0.8
            ),
            AIClausePattern(
                pattern=r'(Figura\s+\d+(?:\.\d+)*)',
                type='figure',
                examples=['Figura 1', 'Figura 201.110'],
                confidence=0.9
            ),
            AIClausePattern(
                pattern=r'(Tabela\s+\d+(?:\.\d+)*)',
                type='table',
                examples=['Tabela 1', 'Tabela G.3'],
                confidence=0.9
            )
        ]

def _match_clauses_with_patterns(
    pdf_text: str,
    ai_patterns: List[AIClausePattern],
    custom_filters: Optional[List[str]] = None,
) -> Set[str]:
    """Extrai cláusulas usando padrões fornecidos."""
    found_clauses = set()
    
    # Se há filtros customizados, usar apenas eles
    if custom_filters:
        for filter_clause in custom_filters:
            # Buscar diretamente no texto
            pattern = re.escape(filter_clause.strip())
            matches = re.finditer(pattern, pdf_text, re.IGNORECASE)
            for match in matches:
                found_clauses.add(filter_clause.strip())
        return found_clauses
    
    # Usar padrões da IA
    for ai_pattern in ai_patterns:
        try:
            matches = re.finditer(ai_pattern.pattern, pdf_text, re.MULTILINE | re.IGNORECASE)
            for match in matches:
                clause_id = match.group(1) if match.groups() else match.group(0)
                found_clauses.add(clause_id.strip())
        except re.error as e:
            logger.warning(f"Erro no padrão regex '{ai_pattern.pattern}': {e}")
            continue
    
    return found_clauses


def extract_clauses_with_ai_patterns(original_path: str, amendment_path: str, model: str):
    """
    Detecta padrões específicos com IA antes de rodar a análise principal.
    """
    detector = AIPatternDetector(model=model)

    try:
        amendment_text = _read_pdf_text(amendment_path)
        ai_patterns = detector.extract_patterns_from_text(amendment_text[:8000])

        if ai_patterns:
            dynamic_patterns = [(pattern.pattern, pattern.type) for pattern in ai_patterns]
            analyzer = EnhancedGapAnalysisProcessor(dynamic_patterns=dynamic_patterns)
            logger.info("IA gerou %s padrões para o documento.", len(dynamic_patterns))
            return analyzer.process_documents(
                original_path,
                amendment_path,
                dynamic_patterns=dynamic_patterns,
            )

        logger.info("IA não encontrou padrões específicos. Usando heurísticas padrões.")
        analyzer = EnhancedGapAnalysisProcessor()
        return analyzer.process_documents(original_path, amendment_path)

    except Exception as exc:
        logger.error("Falha na detecção de padrões com IA: %s", exc)
        analyzer = EnhancedGapAnalysisProcessor()
        return analyzer.process_documents(original_path, amendment_path)


def _read_pdf_text(pdf_path: str) -> str:
    if fitz is None:
        raise RuntimeError("PyMuPDF não está instalado. Instale o pacote 'pymupdf'.")
    doc = fitz.open(pdf_path)
    try:
        return "".join(page.get_text() for page in doc)
    finally:
        doc.close()
