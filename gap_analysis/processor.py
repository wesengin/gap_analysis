"""
Processador principal que compara cláusula por cláusula entre norma e emenda.
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path
from typing import List, Optional, Tuple

try:
    import pandas as pd
except ImportError:  # pragma: no cover
    pd = None  # type: ignore

from .extractor import ImprovedPDFClauseExtractor

logger = logging.getLogger(__name__)


class EnhancedGapAnalysisProcessor:
    """
    Orquestra a extração de cláusulas e monta o dataframe de comparação.
    """

    def __init__(
        self,
        min_clause_length: int = 30,
        dynamic_patterns: Optional[List[Tuple[str, str]]] = None,
        max_context_chars: int = 5000,
    ) -> None:
        self.extractor = ImprovedPDFClauseExtractor(
            min_clause_length=min_clause_length,
            dynamic_patterns=dynamic_patterns,
            max_context_chars=max_context_chars,
        )
        self.max_context_chars = max_context_chars

    def process_documents(
        self,
        original_pdf: str,
        amendment_pdf: str,
        min_clause_length: Optional[int] = None,
        dynamic_patterns: Optional[List[Tuple[str, str]]] = None,
        max_context_chars: Optional[int] = None,
    ) -> pd.DataFrame:
        """
        Compara documentos e retorna um dataframe com o resultado.
        """
        if pd is None:
            raise RuntimeError("pandas não está instalado. Execute `pip install pandas` e tente novamente.")
        self._maybe_update_extractor(
            min_clause_length=min_clause_length,
            dynamic_patterns=dynamic_patterns,
            max_context_chars=max_context_chars,
        )

        amendment_clauses = self.extractor.extract_clauses(amendment_pdf)
        original_text, _ = self.extractor.extract_text_with_structure(original_pdf)

        rows = []
        for clause in amendment_clauses:
            clause_id = clause.clause_id
            amendment_text = clause.text
            original_text_found = self.extractor.find_clause_in_document(clause_id, original_text)

            if original_text_found:
                original_text_display = original_text_found
                status = "Modificada"
            else:
                original_text_display = "❌ NÃO ENCONTRADO (nova cláusula ou número alterado)"
                status = "Nova"

            rows.append(
                {
                    "Clausula": clause_id,
                    "Titulo": clause.full_title,
                    "Tipo": clause.clause_type,
                    "Pagina_Emenda": clause.page_number,
                    "Texto_Original": original_text_display,
                    "Texto_Emenda": amendment_text,
                    "Status": status,
                }
            )

        df = pd.DataFrame(rows)
        logger.info("Análise concluída com %s cláusulas.", len(df))
        return df

    def save_results(self, df: pd.DataFrame, output_path: str) -> None:
        """Salva o dataframe em Excel com larguras amigáveis."""
        if pd is None:
            raise RuntimeError("pandas não está instalado. Execute `pip install pandas` e tente novamente.")
        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)

        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            df.to_excel(writer, sheet_name="Gap Analysis", index=False)

            worksheet = writer.sheets["Gap Analysis"]
            column_widths = {
                "A": 15,  # Clausula
                "B": 30,  # Titulo
                "C": 15,  # Tipo
                "D": 15,  # Pagina_Emenda
                "E": 50,  # Texto_Original
                "F": 50,  # Texto_Emenda
                "G": 15,  # Status
            }

            for column, width in column_widths.items():
                worksheet.column_dimensions[column].width = width

        logger.info("Resultados salvos em %s", output)

    def _maybe_update_extractor(
        self,
        min_clause_length: Optional[int],
        dynamic_patterns: Optional[List[Tuple[str, str]]],
        max_context_chars: Optional[int],
    ) -> None:
        needs_update = any(
            (
                min_clause_length is not None and min_clause_length != self.extractor.min_clause_length,
                dynamic_patterns is not None and dynamic_patterns != self.extractor.dynamic_patterns,
                max_context_chars is not None and max_context_chars != self.extractor.max_context_chars,
            )
        )

        if not needs_update:
            return

        self.extractor = ImprovedPDFClauseExtractor(
            min_clause_length=min_clause_length or self.extractor.min_clause_length,
            dynamic_patterns=dynamic_patterns or self.extractor.dynamic_patterns,
            max_context_chars=max_context_chars or self.extractor.max_context_chars,
        )

        if min_clause_length is not None:
            logger.info("Tamanho mínimo de cláusula atualizado para %s", min_clause_length)
        if dynamic_patterns is not None:
            logger.info("Usando %s padrões dinâmicos.", len(dynamic_patterns))
        if max_context_chars is not None:
            logger.info("Máximo de caracteres de contexto atualizado para %s", max_context_chars)
            self.max_context_chars = max_context_chars


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Compara norma original e emenda.")
    parser.add_argument("original", help="PDF da norma original.")
    parser.add_argument("amendment", help="PDF da emenda ou errata.")
    parser.add_argument(
        "-o",
        "--output",
        help="Arquivo XLSX de saída. Se omitido, apenas exibe estatísticas.",
    )
    parser.add_argument(
        "--min-clause-length",
        type=int,
        default=30,
        help="Número mínimo de caracteres que um trecho precisa para ser considerado cláusula.",
    )
    parser.add_argument(
        "--max-context-chars",
        type=int,
        default=5000,
        help="Quantidade máxima de caracteres capturados ao redor da cláusula.",
    )
    return parser


def run_cli(argv: Optional[List[str]] = None) -> None:
    parser = _build_parser()
    args = parser.parse_args(argv)

    processor = EnhancedGapAnalysisProcessor(
        min_clause_length=args.min_clause_length,
        max_context_chars=args.max_context_chars,
    )

    df = processor.process_documents(args.original, args.amendment)

    if args.output:
        processor.save_results(df, args.output)
        logger.info("Análise finalizada.")
    else:
        print(df[["Clausula", "Status"]].head(20).to_string(index=False))


if __name__ == "__main__":
    run_cli()
