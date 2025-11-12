"""
Utilitários de extração de cláusulas a partir de PDFs de normas técnicas.
"""

from dataclasses import dataclass
import logging
import re
from typing import Dict, List, Optional, Tuple

try:
    import fitz  # PyMuPDF
except ImportError:  # pragma: no cover
    fitz = None  # type: ignore

logger = logging.getLogger(__name__)

@dataclass
class ClauseInfo:
    """Informações sobre uma cláusula extraída"""
    clause_id: str
    text: str
    page_number: int
    clause_type: str
    full_title: str = ""

class ImprovedPDFClauseExtractor:
    """Extrator melhorado de cláusulas de documentos PDF de normas técnicas"""
    
    def __init__(self, min_clause_length: int = 30, dynamic_patterns: List[Tuple[str, str]] = None, max_context_chars: int = 5000):
        self.min_clause_length = min_clause_length
        self.dynamic_patterns = dynamic_patterns or []
        self.max_context_chars = max_context_chars
        # Padrões UNIVERSAIS e INCLUSIVOS para cláusulas de normas técnicas
        self.clause_patterns = [
            # Seções numeradas com título (ex: "6.2 – Título", "201.1.1 * Escopo") 
            # CORRIGIDO: Captura apenas o número, mas mantém o padrão para detecção
            (r'(\d+(?:\.\d+){1,5})\s*[–\-—*]\s*([A-ZÁÀÂÃÉÊÍÔÕÚÇ][^\n\r]{5,100})', 'section'),
            
            # Seções numeradas simples de qualquer tamanho (ex: "201.3.202", "6.2.1", "201.109.2.1")
            (r'(\d+(?:\.\d+){1,5})(?=\s+[A-ZÁÀÂÃÉÊÍÔÕÚÇ])', 'section_simple'),
            
            # Seções mais curtas (ex: "201.2", "201.3") - padrão específico
            (r'(\d+\.\d+)\s{2,}([A-ZÁÀÂÃÉÊÍÔÕÚÇ][^\n\r]{10,200})', 'section_short'),
            
            # Números simples isolados (ex: "2", "3") - que aparecem como seções
            (r'^(\d{1,2})$', 'section_number'),
            
            # Subseções explícitas - RESTAURADO: Mantém o padrão original mas captura só o número
            (r'(Subseção\s+\d+(?:\.\d+){0,6})', 'subsection'),
            
            # Seções com letras de qualquer tamanho (ex: A.1.2, G.1, H.2.3.4)
            (r'\b([A-Z]\.\d+(?:\.\d+)*)\b', 'section_letter'),
            
            # Seções explícitas - RESTAURADO: Mantém detecção mas só captura número essencial
            (r'(Seção\s+[A-Z]\.\d+(?:\.\d+)*)', 'section_explicit'),
            
            # Definições explícitas - RESTAURADO
            (r'(Definição\s+\d+\.\d+(?:\.\d+)*)', 'definition'),
            
            # Tabelas - RESTAURADO: Mantém detecção completa
            (r'["\']?(Tabela\s+[A-Z]?\d+(?:\.\d+)*)["\']?', 'table'),
            
            # Figuras - RESTAURADO: Mantém detecção mas só captura ID essencial
            (r'(Figura\s+[A-Z]?\d+(?:\.\d+)*)', 'figure'),
            (r'(Figure\s+[A-Z]?\d+(?:\.\d+)*)', 'figure'),
            
            # Anexos - RESTAURADO
            (r'(Anexo\s+[A-Z]+)', 'annex'),
            (r'(Annex\s+[A-Z]+)', 'annex'),
            
            # Seções especiais
            (r'(Introdução|Bibliografia)', 'special'),
            (r'(Índice\s+de\s+termos[^\n]*)', 'special'),
        ]
    
    def debug_extraction(self, pdf_path: str, target_clauses: List[str] = None) -> None:
        """Debug da extração para identificar onde cláusulas estão sendo perdidas"""
        if target_clauses is None:
            target_clauses = ['201.2', '201.3', '201.106']
            
        logger.info(f"🔍 DEBUG: Analisando {pdf_path} procurando por {target_clauses}")
        
        text, page_info = self.extract_text_with_structure(pdf_path)
        if not text:
            print("❌ Falha na extração de texto")
            return
        
        found_clause_ids = set()
        
        for pattern, clause_type in self.clause_patterns:
            matches = re.finditer(pattern, text, re.MULTILINE | re.IGNORECASE)
            
            for match in matches:
                clause_id = self.clean_clause_id(match.group(1))
                
                # Debug específico para as cláusulas alvo
                if clause_id in target_clauses:
                    print(f'\n🔍 ENCONTROU: {clause_id} (tipo: {clause_type})')
                    print(f'  Match: {match.groups()}')
                    
                    # Verificar duplicata
                    if clause_id in found_clause_ids:
                        print(f'  ❌ REJEITADO: Duplicata')
                        continue
                    
                    # Verificar validação
                    is_valid = self.is_valid_clause(clause_id, clause_type)
                    print(f'  Validação: {"✅ VÁLIDO" if is_valid else "❌ INVÁLIDO"}')
                    
                    if not is_valid:
                        continue
                    
                    # Extrair contexto
                    start_pos = match.start()
                    context_text = self.extract_clause_context(text, start_pos, max_length=self.max_context_chars, clause_id=clause_id)
                    
                    # Validar contexto
                    valid_context = self.is_valid_context(context_text, clause_id)
                    print(f'  Contexto: {"✅ VÁLIDO" if valid_context else "❌ INVÁLIDO"}')
                    print(f'  Contexto texto: {context_text[:100]}...')
                    
                    if not valid_context:
                        continue
                        
                    print(f'  ✅ ACEITO FINAL!')
                    found_clause_ids.add(clause_id)
        
        print(f'\n=== RESULTADO DEBUG ===')
        found_targets = [c for c in found_clause_ids if c in target_clauses]
        print(f'Cláusulas alvo aceitas: {found_targets}')
        print(f'Cláusulas alvo perdidas: {[c for c in target_clauses if c not in found_targets]}')

    def extract_text_with_structure(self, pdf_path: str) -> Tuple[str, List[Dict]]:
        """Extrai texto preservando estrutura de páginas"""
        if fitz is None:
            raise RuntimeError("PyMuPDF não está instalado. Instale o pacote 'pymupdf'.")
        try:
            doc = fitz.open(pdf_path)
            full_text = ""
            page_info = []
            
            for page_num in range(len(doc)):
                page = doc.load_page(page_num)
                text = page.get_text()
                
                page_start = len(full_text)
                full_text += text + "\n"
                page_end = len(full_text)
                
                page_info.append({
                    'page_num': page_num + 1,
                    'start_pos': page_start,
                    'end_pos': page_end,
                    'text': text
                })
            
            doc.close()
            return full_text, page_info
        except Exception as e:
            logger.error(f"Erro ao extrair texto do PDF {pdf_path}: {e}")
            return "", []
    
    def get_page_number(self, position: int, page_info: List[Dict]) -> int:
        """Determina o número da página baseado na posição no texto"""
        for page in page_info:
            if page['start_pos'] <= position <= page['end_pos']:
                return page['page_num']
        return 1
    
    def clean_clause_id(self, clause_id: str) -> str:
        """Limpa e normaliza o ID da cláusula"""
        # Remove espaços extras e caracteres especiais
        clause_id = clause_id.strip()
        clause_id = re.sub(r'\s+', ' ', clause_id)
        return clause_id
    
    def extract_clean_clause_id(self, raw_clause_id: str, clause_type: str) -> str:
        """Extrai apenas a parte essencial do ID da cláusula, removendo texto extra"""
        if not raw_clause_id:
            return ""
        
        cleaned = self.clean_clause_id(raw_clause_id)
        
        # Para diferentes tipos de cláusulas, manter identificação única para evitar duplicatas
        if clause_type in ['subsection', 'section_explicit', 'definition', 'figure', 'table', 'annex']:
            # Para estes tipos, manter o prefixo para evitar conflito com seções numéricas
            patterns = {
                'subsection': r'(Subseção\s+\d+(?:\.\d+)*)',
                'section_explicit': r'(Seção\s+[A-Z]\.\d+(?:\.\d+)*)',
                'definition': r'(Definição\s+\d+\.\d+(?:\.\d+)*)',
                'figure': r'(Figura?\s+[A-Z]?\d+(?:\.\d+)*)',
                'table': r'(Tabela\s+[A-Z]?\d+(?:\.\d+)*)',
                'annex': r'(Anexo?\s+[A-Z]+)'
            }
            
            pattern = patterns.get(clause_type)
            if pattern:
                match = re.search(pattern, cleaned, re.IGNORECASE)
                if match:
                    # Retornar o ID completo com prefixo para evitar duplicatas
                    return match.group(1)
        
        # Para seções numéricas normais, apenas remover texto após traços
        if '–' in cleaned or '—' in cleaned or '-' in cleaned:
            # Pegar apenas a parte antes do traço/hífen
            for separator in ['–', '—', '-']:
                if separator in cleaned:
                    parts = cleaned.split(separator, 1)
                    if parts[0].strip():
                        cleaned = parts[0].strip()
                        break
        
        return cleaned
    
    def extract_clauses(self, pdf_path: str) -> List[ClauseInfo]:
        """Extrai todas as cláusulas do PDF com método melhorado"""
        logger.info(f"Extraindo cláusulas de: {pdf_path}")
        
        text, page_info = self.extract_text_with_structure(pdf_path)
        if not text:
            return []

        clauses = []
        found_clause_ids = set()
        
        # Determinar quais padrões usar
        patterns_to_use = []
        
        if self.dynamic_patterns:
            # Se há padrões dinâmicos, usar apenas eles (modo "Usar apenas filtros customizados")
            patterns_to_use = self.dynamic_patterns
            logger.info(f"Usando {len(self.dynamic_patterns)} padrões dinâmicos gerados por IA")
        else:
            # Usar padrões padrão
            patterns_to_use = self.clause_patterns
            logger.info(f"Usando {len(self.clause_patterns)} padrões pré-definidos")
        
        # Aplicar cada padrão
        for pattern, clause_type in patterns_to_use:
            matches = re.finditer(pattern, text, re.MULTILINE | re.IGNORECASE)
            
            for match in matches:
                # Extrair ID da cláusula com limpeza inteligente
                raw_clause_id = match.group(1)
                clause_id = self.extract_clean_clause_id(raw_clause_id, clause_type)
                
                # Evitar duplicatas
                if clause_id in found_clause_ids:
                    continue
                
                # Validar se é realmente uma cláusula (filtros de qualidade)
                if not self.is_valid_clause(clause_id, clause_type):
                    continue
                
                # Extrair contexto
                start_pos = match.start()
                context_text = self.extract_clause_context(text, start_pos, max_length=self.max_context_chars, clause_id=clause_id)
                
                # Validar contexto da cláusula - MUITO PERMISSIVO
                if not self.is_valid_context(context_text, clause_id):
                    continue
                
                found_clause_ids.add(clause_id)
                
                # Determinar página
                page_num = self.get_page_number(start_pos, page_info)
                
                # Extrair título se disponível - CORRIGIDO para novos padrões
                full_title = ""
                
                # Com os novos padrões, sempre extrair título do contexto
                full_title = self.extract_title_from_context(context_text, clause_id)
                
                clause_info = ClauseInfo(
                    clause_id=clause_id,
                    text=context_text,
                    page_number=page_num,
                    clause_type=clause_type,
                    full_title=full_title
                )
                
                clauses.append(clause_info)
        
        # Ordenar cláusulas
        clauses = self.sort_clauses(clauses)
        
        logger.info(f"Encontradas {len(clauses)} cláusulas válidas")
        
        # FILTRO FINAL: Remover lixo óbvio APÓS extração
        filtered_clauses = []
        for clause in clauses:
            # Filtrar números soltos como "10", "11", "12", "13", "14", "15"
            if re.match(r'^\d{1,2}$', clause.clause_id):
                continue
            
            # Filtrar ICS codes como "11.040.01"
            if re.match(r'^\d{2}\.\d{3}\.\d{2}$', clause.clause_id):
                continue
            
            filtered_clauses.append(clause)
        
        logger.info(f"Após filtro final: {len(filtered_clauses)} cláusulas")
        return filtered_clauses
    
    def is_valid_clause(self, clause_id: str, clause_type: str) -> bool:
        """Valida se é uma cláusula válida - versão MAIS INCLUSIVA"""
        if not clause_id or len(clause_id.strip()) < 1:
            return False
        
        clause_id = clause_id.strip()
        
        # ===== FILTROS DE LIXO ABSOLUTO =====
        
        # LIXO ÓBVIO
        if re.match(r'\d{2}\.\d{2}\.\d{4}', clause_id):  # Datas (ex: 25.01.2023)
            return False
        if re.match(r'^\d+\.\d{3,}$', clause_id):  # ICS codes (ex: 11.040.01)
            return False
        if clause_id in ['000', '0', '026.020.001', '90.909.631']:
            return False
        if re.match(r'^p\.\d+$', clause_id):  # Páginas (ex: p.15)
            return False
        if clause_id.isdigit() and int(clause_id) > 1000:  # Números muito grandes
            return False
        if 'CNPJ' in clause_id or 'CPF' in clause_id:
            return False
        if re.match(r'^\d+/\d+$', clause_id):  # Frações simples
            return False
        if re.match(r'^\d{4}$', clause_id):  # Anos (ex: 2022, 2014)
            return False
            
        # ===== PADRÕES VÁLIDOS MAIS INCLUSIVOS =====
        
        # Aceitar números simples pequenos (ex: 1, 2, 3, 15)
        if clause_id.isdigit() and 1 <= int(clause_id) <= 100:
            return True
        
        # Aceitar seções numeradas de qualquer tamanho (ex: 6.2, 201.1.1, 201.109.2.1)
        if re.match(r'^[A-Z]?\d+(\.\d+){1,6}$', clause_id):
            return True
        
        # Aceitar seções com letras (ex: G.1, G.2, A.1, B.3)
        if re.match(r'^[A-Z]\.\d+(\.\d+)*$', clause_id):
            return True
            
        # Aceitar letras isoladas (ex: G, A, B) - para anexos
        if re.match(r'^[A-Z]+$', clause_id) and len(clause_id) <= 3:
            return True
            
        # Aceitar subseções explícitas
        if clause_id.startswith('Subseção'):
            return True
            
        # Aceitar seções explícitas
        if clause_id.startswith('Seção'):
            return True
            
        # Aceitar definições
        if clause_id.startswith('Definição'):
            return True
            
        # Aceitar tabelas e figuras (incluindo com aspas)
        if any(word in clause_id for word in ['Tabela', 'Figura', 'Figure']):
            return True
            
        # Aceitar anexos
        if clause_id.startswith(('Anexo', 'Annex')):
            return True
            
        # Aceitar seções especiais
        if clause_id in ['Introdução', 'Bibliografia'] or 'Índice de termos' in clause_id:
            return True
            
        # Se chegou aqui, é lixo
        return False
    
    def is_valid_context(self, context_text: str, clause_id: str) -> bool:
        """Valida se o contexto da cláusula é válido - MUITO MAIS PERMISSIVO"""
        if not context_text or len(context_text.strip()) < self.min_clause_length:
            return False
        
        # Para seções numeradas importantes (especialmente 201.x), ser MUITO permissivo
        if re.match(r'^\d+\.\d+', clause_id):  # 201.2, 201.3, 201.106, etc.
            return True
        
        if re.match(r'^\d+\.\d+\.\d+', clause_id):  # 201.3.202, etc.
            return True
            
        # Para subseções, figuras, tabelas, anexos, etc. (com prefixos completos)
        if any(clause_id.startswith(prefix) for prefix in ['Subseção', 'Figura', 'Tabela', 'Anexo', 'Seção', 'Definição']):
            return True
        
        # Para seções com letras (G.1, A.1, etc.)
        if re.match(r'^[A-Z]\.\d+', clause_id):
            return True
        
        # Para números simples (1, 2, 3, etc.)
        if clause_id.isdigit():
            return True
        
        # Para letras isoladas (G, A, B)
        if re.match(r'^[A-Z]+$', clause_id) and len(clause_id) <= 3:
            return True
        
        context_lower = context_text.lower()
        
        # Filtrar apenas contextos que são CLARAMENTE lixo
        lixo_context_patterns = [
            r'exemplar\s+gratuito.*para.*uso.*exclusivo',
            r'impresso.*\d{2}/\d{2}/\d{4}',
            r'©.*abnt.*\d{4}.*todos\s+os\s+direitos\s+reservados',
            r'^página\s*\d+\s*de\s*\d+\s*$',
        ]
        
        for pattern in lixo_context_patterns:
            if re.search(pattern, context_lower):
                return False
        
        # Se chegou aqui, aceitar
        return True
    
    def extract_clause_context(self, text: str, start_pos: int, max_length: int = 5000, clause_id: str = None) -> str:
        """Extrai contexto ao redor da cláusula - CONTEXTO COMPLETO E EXPANDIDO"""
        # Tentar encontrar o fim natural da cláusula
        end_pos = start_pos + max_length
        
        # Procurar por próxima cláusula ou quebra natural - MELHORADO
        next_clause_patterns = [
            # Cláusulas numeradas com traços (ex: 201.3.202 – Título)
            r'\n\s*\d+(?:\.\d+){1,5}\s*[–\-—]',
            # Cláusulas numeradas simples no início da linha (ex: 201.3.202\n)
            r'\n\s*\d+(?:\.\d+){1,5}(?=\s*\n|\s+[A-ZÁÀÂÃÉÊÍÔÕÚÇ])',
            # Cláusulas numeradas isoladas (ex: 201.3.202)
            r'\n\s*\d+(?:\.\d+){2,5}(?=\s)',
            # Quebras múltiplas
            r'\n\n\n',
            # Cabeçalhos em maiúsculas
            r'\n\s*[A-Z][A-Z\s]+\n',
            # Padrões específicos de fim de seção
            r'\n\s*NOTA\s+\d+',
            r'\n\s*Exemplar gratuito',
            r'\n\s*©\s+\w+',
            # Padrões de numeração específicos (ABNT)
            r'\n\s*\d+\s*$',  # Números isolados em linha
            r'\n\s*ABNT NBR',  # Referência a normas
            r'\n\s*© IEC',    # Copyright IEC
        ]
        
        best_end = end_pos
        
        for pattern in next_clause_patterns:
            match = re.search(pattern, text[start_pos:end_pos])
            if match:
                potential_end = start_pos + match.start()
                
                # NOVO: Verificar se é uma repetição da mesma cláusula
                if clause_id and self.is_same_clause_repetition(text, start_pos, potential_end, clause_id):
                    continue  # Ignorar repetições da mesma cláusula
                
                # Pegar o menor fim encontrado (mais próximo)
                if potential_end < best_end and potential_end > start_pos + 50:  # Pelo menos 50 chars
                    best_end = potential_end
        
        end_pos = best_end
        context = text[start_pos:end_pos].strip()
        
        # Limpar texto desnecessário do final
        context = self.clean_clause_end(context)
        
        # Se o contexto for muito curto, aumentar ligeiramente, mas respeitando o limite
        if len(context) < 150:
            extended_end = min(start_pos + 1000, start_pos + max_length)  # Respeitar limite
            context = text[start_pos:extended_end].strip()
            context = self.clean_clause_end(context)
        
        # Garantir que o resultado final não exceda o limite máximo
        if len(context) > max_length:
            context = context[:max_length].strip()
        
        return context
    
    def clean_clause_end(self, context: str) -> str:
        """Remove texto desnecessário do final da cláusula"""
        # Padrões que indicam fim da cláusula
        end_patterns = [
            r'\n\s*Exemplar gratuito.*',
            r'\n\s*©.*',
            r'\n\s*\d+\s*$',  # Números isolados no final
            r'\n\s*ABNT NBR.*',
            r'\n\s*© IEC.*',
            r'\n\s*Todos os direitos reservados.*',
            r'\n\s*\(Impresso:.*',
        ]
        
        for pattern in end_patterns:
            context = re.sub(pattern, '', context, flags=re.IGNORECASE | re.DOTALL)
        
        return context.strip()
    
    def is_same_clause_repetition(self, text: str, start_pos: int, potential_end: int, current_clause_id: str) -> bool:
        """Verifica se o padrão encontrado é uma repetição da mesma cláusula no meio do texto"""
        if not current_clause_id:
            return False
            
        # Extrair o texto ao redor do potential_end
        window_start = max(0, potential_end - 50)
        window_end = min(len(text), potential_end + 200)
        window_text = text[window_start:window_end]
        
        # Padrões que indicam repetição da mesma cláusula
        repetition_patterns = [
            # Ex: "Subseção 6.11 – SISTEMAS DE ALARME..."
            rf'(Subseção\s+{re.escape(current_clause_id)}\s*[–\-—])',
            # Ex: "6.11 – SISTEMAS DE ALARME..." (repetido)
            rf'({re.escape(current_clause_id)}\s*[–\-—])',
            # Ex: "Seção 6.11 – SISTEMAS..."
            rf'(Seção\s+{re.escape(current_clause_id)}\s*[–\-—])',
        ]
        
        for pattern in repetition_patterns:
            if re.search(pattern, window_text, re.IGNORECASE):
                # Verificar se é realmente no meio do conteúdo (não uma nova cláusula real)
                # Se está muito próximo do início, provavelmente é a mesma cláusula repetida
                if potential_end - start_pos < 1000:  # Menos de 1000 chars = provavelmente repetição
                    return True
        
        return False
    
    def extract_title_from_context(self, context: str, clause_id: str) -> str:
        """Extrai título do contexto da cláusula - VERSÃO MELHORADA"""
        if not context:
            return ""
        
        lines = context.split('\n')
        
        # Procurar linha que contém o clause_id seguido de título
        for line in lines[:5]:  # Primeiras 5 linhas
            line = line.strip()
            if clause_id in line:
                # Tentar extrair título após o número e traço
                title_patterns = [
                    # Padrão com traço: "6.2 – Título"
                    rf'{re.escape(clause_id)}\s*[–\-—*]\s*(.+)',
                    # Padrão com espaços: "6.2  Título"  
                    rf'{re.escape(clause_id)}\s{2,}(.+)',
                    # Padrão simples: "6.2 Título"
                    rf'{re.escape(clause_id)}\s+(.+)',
                    # Para figuras, tabelas, etc.: "Figura 1 – Título"
                    rf'(?:Figura|Figure|Tabela|Anexo|Subseção|Seção)\s+{re.escape(clause_id)}(?:\s*[–\-—*]\s*)?(.+)',
                ]
                
                for pattern in title_patterns:
                    match = re.search(pattern, line, re.IGNORECASE)
                    if match:
                        title = match.group(1).strip()
                        # Limpar título
                        title = re.sub(r'\s+', ' ', title)
                        # Remover caracteres indesejados do final
                        title = re.sub(r'[\.]{3,}.*', '', title)  # Remove "..." e tudo após
                        if len(title) > 3 and len(title) < 200:
                            return title
        
        return ""
    
    def sort_clauses(self, clauses: List[ClauseInfo]) -> List[ClauseInfo]:
        """Ordena cláusulas numericamente"""
        def clause_sort_key(clause: ClauseInfo):
            clause_id = clause.clause_id
            
            # Extrair números da cláusula para ordenação
            numbers = re.findall(r'\d+', clause_id)
            if numbers:
                # Converter para tupla de inteiros para ordenação natural
                return tuple(int(n) for n in numbers)
            
            # Para cláusulas não numéricas, usar ordenação alfabética
            return (999, clause_id)
        
        return sorted(clauses, key=clause_sort_key)
    
    def find_clause_in_document(self, clause_id: str, text: str) -> Optional[str]:
        """Encontra uma cláusula específica no documento original"""
        # Múltiplas estratégias de busca
        search_strategies = [
            # Busca exata com diferentes delimitadores
            rf'\b{re.escape(clause_id)}\s*[–\-—]\s*[^\n]+(?:\n(?!\s*\d+\.)[^\n]*)*',
            rf'\b{re.escape(clause_id)}\s+[A-Z][^\n]+(?:\n(?!\s*\d+\.)[^\n]*)*',
            
            # Busca por linha que começa com a cláusula
            rf'^{re.escape(clause_id)}\b.*?(?=^\d+\.|\n\n|\Z)',
            
            # Busca mais flexível
            rf'{re.escape(clause_id)}[^\n]*(?:\n(?!\s*\d+\.)[^\n]*)*',
        ]
        
        for pattern in search_strategies:
            match = re.search(pattern, text, re.MULTILINE | re.DOTALL | re.IGNORECASE)
            if match:
                result = match.group(0).strip()
                if len(result) > 10:  # Garantir que encontrou conteúdo substancial
                    return result
        
        return None
