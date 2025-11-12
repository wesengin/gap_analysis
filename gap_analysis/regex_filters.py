"""
Geração de regex a partir de descrições em linguagem natural.
"""

import logging
import re
from typing import List, Tuple

logger = logging.getLogger(__name__)

class AIRegexGenerator:
    """Gerador de regex usando IA para filtros avançados"""
    
    def __init__(self, model: str = "gpt-4o-mini"):
        self.model = model
        
    def generate_regex_patterns(self, natural_descriptions: List[str]) -> List[Tuple[str, str, str]]:
        """
        Converte descrições naturais em padrões regex para normas técnicas
        
        Args:
            natural_descriptions: Lista de descrições em linguagem natural
            
        Returns:
            Lista de tuplas (regex_pattern, clause_type, description)
        """
        try:
            if "claude" in self.model.lower():
                return self._generate_with_claude(natural_descriptions)
            else:
                return self._generate_with_openai(natural_descriptions)
                
        except Exception as e:
            logger.error(f"Erro ao gerar regex com IA: {e}")
            # Fallback para regex simples
            return self._fallback_regex(natural_descriptions)
    
    def _generate_with_openai(self, descriptions: List[str]) -> List[Tuple[str, str, str]]:
        """Gera regex usando OpenAI"""
        
        prompt = self._build_prompt(descriptions)
        
        from openai import OpenAI

        client = OpenAI()
        response = client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": "Você é um especialista em regex para documentos de normas técnicas."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1
        )
        
        return self._parse_ai_response(response.choices[0].message.content)
    
    def _generate_with_claude(self, descriptions: List[str]) -> List[Tuple[str, str, str]]:
        """Gera regex usando Claude"""
        
        prompt = self._build_prompt(descriptions)
        
        import anthropic

        client = anthropic.Anthropic()
        response = client.messages.create(
            model=self.model,
            max_tokens=2000,
            temperature=0.1,
            messages=[
                {"role": "user", "content": prompt}
            ]
        )
        
        return self._parse_ai_response(response.content[0].text)
    
    def _build_prompt(self, descriptions: List[str]) -> str:
        """Constrói o prompt para a IA"""
        
        descriptions_text = "\n".join([f"{i+1}. {desc}" for i, desc in enumerate(descriptions)])
        
        return f"""
Converta as seguintes descrições em linguagem natural em padrões regex específicos para documentos de normas técnicas (IEC, ISO, ABNT).

DESCRIÇÕES:
{descriptions_text}

INSTRUÇÕES:
1. Crie regex patterns precisos que capturem o ID da cláusula e contexto relevante
2. Use grupos de captura: (clause_id) e (context)
3. Considere variações de formatação em normas técnicas
4. Para cada descrição, forneça:
   - Regex pattern
   - Tipo de cláusula (ex: requirement, test, figure, table, section)
   - Descrição do que o regex captura

EXEMPLOS DE PADRÕES PARA NORMAS:
- Requisitos obrigatórios: r'(\\d+(?:\\.\\d+)*)[\\s\\-–—]+([^\\n]*?\\bdeve\\b[^\\n]*)'
- Figuras: r'(Figura\\s+\\d+(?:\\.\\d+)*)[\\s\\-–—]*([^\\n]*)'
- Seções específicas: r'(\\d+\\.\\d+)[\\s\\-–—]+([^\\n]*?\\balarme\\b[^\\n]*)'
- Palavras-chave: r'(\\d+(?:\\.\\d+)*)[\\s\\-–—]+([^\\n]*?\\btemperatura\\b[^\\n]*)'

FORMATO DE RESPOSTA (JSON):
```json
[
  {{
    "regex": "pattern_here",
    "type": "clause_type",
    "description": "descrição do que captura"
  }},
  ...
]
```

Responda APENAS com o JSON, sem texto adicional.
"""
    
    def _parse_ai_response(self, response: str) -> List[Tuple[str, str, str]]:
        """Analisa a resposta da IA e extrai os padrões regex"""
        
        try:
            import json
            
            # Extrair JSON da resposta
            json_start = response.find('[')
            json_end = response.rfind(']') + 1
            
            if json_start >= 0 and json_end > json_start:
                json_text = response[json_start:json_end]
                patterns_data = json.loads(json_text)
                
                patterns = []
                for item in patterns_data:
                    regex = item.get('regex', '')
                    clause_type = item.get('type', 'ai_generated')
                    description = item.get('description', '')
                    
                    # Validar regex
                    try:
                        re.compile(regex)
                        patterns.append((regex, clause_type, description))
                    except re.error as e:
                        logger.warning(f"Regex inválido gerado pela IA: {regex} - {e}")
                        # Tentar fallback
                        fallback = self._create_simple_regex(description)
                        if fallback:
                            patterns.append(fallback)
                
                return patterns
                
        except Exception as e:
            logger.error(f"Erro ao analisar resposta da IA: {e}")
        
        # Fallback se não conseguir analisar
        return self._fallback_regex([response])
    
    def _fallback_regex(self, descriptions: List[str]) -> List[Tuple[str, str, str]]:
        """Cria regex simples como fallback"""
        
        patterns = []
        for i, desc in enumerate(descriptions):
            # Verificar se é um padrão numérico específico (ex: 202.6.2.3.2)
            numeric_pattern = re.search(r'\b(\d+(?:\.\d+)+)\b', desc)
            if numeric_pattern:
                specific_number = numeric_pattern.group(1)
                # Criar regex para encontrar essa cláusula específica
                regex = rf'({re.escape(specific_number)})\s*[-–—]*\s*([^\n]*)'
                patterns.append((regex, 'specific_clause', f"Cláusula específica: {specific_number}"))
                continue
            
            # Extrair palavras-chave principais
            words = re.findall(r'\b\w+\b', desc.lower())
            
            if words:
                # Criar padrão simples para palavras-chave
                main_words = [w for w in words if len(w) > 3 and w not in ['para', 'com', 'que', 'sobre', 'todas', 'encontrar']]
                
                if main_words:
                    word_pattern = '|'.join(re.escape(word) for word in main_words[:3])  # Usar até 3 palavras
                    regex = rf'(\d+(?:\.\d+)*)\s+([^\n]*?(?:{word_pattern})[^\n]*)'
                    patterns.append((regex, 'ai_fallback', f"Busca por: {', '.join(main_words[:3])}"))
        
        return patterns
    
    def _create_simple_regex(self, description: str) -> Tuple[str, str, str]:
        """Cria um regex simples baseado na descrição"""
        
        # Padrões comuns
        if 'temperatura' in description.lower():
            return (r'(\d+(?:\.\d+)*)\s+([^\n]*?\btemperatura\b[^\n]*)', 'parameter', 'Menções a temperatura')
        elif 'deve' in description.lower():
            return (r'(\d+(?:\.\d+)*)\s+([^\n]*?\bdeve\b[^\n]*)', 'requirement', 'Requisitos obrigatórios')
        elif 'alarme' in description.lower():
            return (r'(\d+(?:\.\d+)*)\s+([^\n]*?\balarme\b[^\n]*)', 'alarm', 'Sistema de alarmes')
        elif 'ensaio' in description.lower():
            return (r'(\d+(?:\.\d+)*)\s+([^\n]*?\bensaio\b[^\n]*)', 'test', 'Procedimentos de ensaio')
        elif 'figura' in description.lower():
            return (r'(Figura\s+\d+(?:\.\d+)*)\s*[-–—]*\s*([^\n]*)', 'figure', 'Figuras e ilustrações')
        elif 'tabela' in description.lower():
            return (r'(Tabela\s+\d+(?:\.\d+)*)\s*[-–—]*\s*([^\n]*)', 'table', 'Tabelas de dados')
        else:
            # Busca genérica por palavras-chave
            words = re.findall(r'\b\w+\b', description.lower())
            main_words = [w for w in words if len(w) > 3][:2]
            if main_words:
                word_pattern = '|'.join(re.escape(word) for word in main_words)
                return (rf'(\d+(?:\.\d+)*)\s+([^\n]*?(?:{word_pattern})[^\n]*)', 'keyword', f"Palavras: {', '.join(main_words)}")
        
        return None

