# Sistema para análise de erratas de normas

Ferramenta enxuta para extrair cláusulas de uma norma original e compará-las com o texto de emendas ou erratas. A saída padrão é um `.xlsx` com resumos das cláusulas, página, tipo identificado e o status (nova/modificada). As integrações opcionais com IA classificam impacto, sugerem filtros em regex e ajustam padrões de detecção.

## Visão geral

```
.
├── gap_analysis/
│   ├── extractor.py          # Extração e limpeza das cláusulas
│   ├── processor.py          # Orquestra a comparação e oferece o CLI
│   ├── ai_analysis.py        # Colunas extras (impacto, recomendações, etc.)
│   ├── pattern_detection.py  # Geração de padrões dinâmicos com IA
│   ├── regex_filters.py      # Conversão de descrições em regex
│   └── __main__.py           # Permite `python -m gap_analysis`
├── streamlit_app.py          # UI interativa
├── requirements.txt
└── README.md
```

## Instalação rápida

1. Use Python 3.10+ em um ambiente virtual.
2. Instale as dependências básicas:
   ```bash
   pip install -r requirements.txt
   ```
3. Para recursos de IA crie um `.env` (ou exporte variáveis) com as chaves que tiver:
   ```
   OPENAI_API_KEY=sk-...
   ANTHROPIC_API_KEY=...   # apenas se usar modelos Claude
   ```

## Linha de comando

O processador padrão roda direto pela linha de comando:

```bash
python -m gap_analysis \
  /caminho/norma_original.pdf \
  /caminho/emenda.pdf \
  --min-clause-length 30 \
  --max-context-chars 5000 \
  --output resultados.xlsx
```

Sem `--output` o script imprime um recorte das primeiras cláusulas encontradas. Caso falte algum pacote (ex.: `PyMuPDF` ou `pandas`) o erro já explica qual dependência instalar.

## Uso programático

```python
from gap_analysis import EnhancedGapAnalysisProcessor

processor = EnhancedGapAnalysisProcessor(min_clause_length=40)
df = processor.process_documents("norma.pdf", "emenda.pdf")
processor.save_results(df, "resultado.xlsx")
```

### Complementos com IA

| Módulo | O que faz | Dependências |
| ------ | --------- | ------------ |
| `gap_analysis.ai_analysis` | Adiciona colunas como impacto, tipo de mudança e recomendações | `OPENAI_API_KEY` ou `ANTHROPIC_API_KEY` |
| `gap_analysis.pattern_detection` | Gera padrões específicos para o PDF analisado antes da extração | mesma chave usada no modelo escolhido |
| `gap_analysis.regex_filters` | Converte descrições em linguagem natural em regex | mesma chave usada no modelo escolhido |

Todos os módulos têm fallback em regras heurísticas caso as APIs não estejam disponíveis.

## Interface Streamlit

```
streamlit run streamlit_app.py
```

A página suporta:
- Upload dos PDFs (norma original + errata).
- Ajustes de tamanho mínimo de cláusula e contexto.
- Geração de regex via IA para aplicar filtros personalizados.
- Execução com padrões detectados automaticamente.
- Enriquecimento do resultado com classificação de impacto.

As colunas adicionadas aparecem no download do Excel diretamente pela interface.

## Boas práticas

- Trabalhe sempre com PDFs pesquisáveis (se necessário, faça OCR antes).
- Quanto mais limpos os nomes dos arquivos, mais fácil distinguir norma de emenda.
- Use `--min-clause-length` maior para normas com muitas notas curtas.
- Se rodar a versão Streamlit em produção, configure as chaves de API no ambiente do servidor e não diretamente no app.

## Licença e contribuições

O repositório está pronto para receber ajustes pontuais (novos padrões de extração, heurísticas de pós-processamento, traduções da interface). Abra issues ou proponha um merge request descrevendo o problema e o PDF utilizado no teste.
