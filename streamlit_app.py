import streamlit as st
import pandas as pd
import io
import os
import sys
import re
from datetime import datetime

# Adicionar o diretório atual ao path para importar nossos módulos
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from gap_analysis.processor import EnhancedGapAnalysisProcessor
from gap_analysis.ai_analysis import enhance_dataframe_with_ai
from gap_analysis.pattern_detection import extract_clauses_with_ai_patterns
from gap_analysis.regex_filters import AIRegexGenerator

def main():
    st.set_page_config(
        page_title="Gap Analysis - Normas vs Emendas",
        page_icon="📋",
        layout="wide"
    )
    
    # Inicializar session state
    if 'analysis_completed' not in st.session_state:
        st.session_state.analysis_completed = False
    if 'df_result' not in st.session_state:
        st.session_state.df_result = None
    if 'excel_buffer' not in st.session_state:
        st.session_state.excel_buffer = None
    
    st.title("📋 Sistema de Gap Analysis")
    st.markdown("### *Automatiza a comparação entre normas técnicas e suas emendas*")
    
    # Sidebar com configurações avançadas
    with st.sidebar:
        st.header("⚙️ Configurações")
        
        # Configuração de IA Avançada
        st.subheader("🤖 Análise com IA")
        use_ai_analysis = st.checkbox(
            "Habilitar análise avançada com IA",
            value=False,
            help="Adiciona colunas de classificação inteligente, impacto e recomendações"
        )
        
        if use_ai_analysis:
            ai_model = st.selectbox(
                "Modelo de IA",
                options=[
                    "gpt-4o-mini",
                    "gpt-4o", 
                    "gpt-3.5-turbo",
                    "claude-3-haiku",
                    "claude-3-sonnet"
                ],
                index=0,
                help="Escolha o modelo para análise avançada"
            )
            
            st.info("📌 A análise com IA adiciona:")
            st.markdown("""
            - **Classificação**: Cláusula válida ou falso positivo
            - **Nível de Equivalência**: Idêntica, Similar, Diferente
            - **Tipo de Mudança**: Adição, Modificação, Remoção
            - **Nível de Impacto**: Alto, Médio, Baixo
            - **Recomendações**: Sugestões específicas
            """)
        else:
            ai_model = None
        
        # Detecção de Padrões com IA
        st.subheader("🔍 Detecção de Padrões")
        use_ai_patterns = st.checkbox(
            "Habilitar detecção inteligente de padrões",
            value=False,
            help="IA analisa o documento inteiro para extrair padrões específicos de cláusulas"
        )
        
        if use_ai_patterns:
            pattern_model = st.selectbox(
                "Modelo para detecção de padrões",
                options=[
                    "gpt-4o-mini",
                    "gpt-4o",
                    "claude-3-haiku", 
                    "claude-3-sonnet"
                ],
                index=0,
                help="Modelo de IA para análise de padrões"
            )
            
            st.info("🎯 A detecção de padrões:")
            st.markdown("""
            - Analisa o PDF completo da emenda
            - Identifica padrões únicos do documento
            - Melhora a precisão da extração
            - Adapta-se ao formato específico
            """)
        else:
            pattern_model = None
        
        # Filtros Avançados com IA
        st.subheader("🤖 Filtros Avançados com IA")
        
        # Opção de estratégia de filtros
        filter_strategy = st.radio(
            "Estratégia de filtros",
            options=["Combinar com padrões pré-definidos", "Usar apenas filtros com IA"],
            index=0,
            help="Escolha se quer combinar seus filtros com os padrões pré-definidos do sistema ou usar apenas os filtros gerados pela IA"
        )
        
        # Modelo de IA para filtros avançados (sempre visível)
        filter_ai_model = st.selectbox(
            "Modelo de IA para filtros avançados",
            options=["gpt-4o-mini", "gpt-4o", "claude-3-5-sonnet-20240620", "claude-3-haiku-20240307"],
            index=0,
            help="Escolha o modelo de IA para converter seus filtros em padrões regex"
        )
        
        # Campo de filtros personalizados
        natural_language_filters = st.text_area(
            "Descrições em linguagem natural",
            placeholder="Digite descrições em linguagem natural, um por linha:\nex: encontrar todas as menções a temperatura\nex: requisitos obrigatórios usando 'deve'\nex: cláusulas sobre sistema de alarme\nex: seções que falam de ensaios",
            help="Descreva em linguagem natural o que você quer encontrar. A IA transformará em padrões regex automaticamente",
            height=120,
            key="natural_language_filters"
        )
        
        # Filtros por tipo de mudança
        filter_types = st.multiselect(
            "Filtrar por tipo de mudança",
            options=["Nova", "Modificada", "Removida", "Inalterada"],
            default=[],
            help="Selecione os tipos de mudança que deseja incluir"
        )
        
        # Configurações avançadas
        with st.expander("⚙️ Opções Avançadas"):
            min_clause_length = st.slider(
                "Tamanho mínimo da cláusula",
                min_value=10,
                max_value=100,
                value=30,
                help="Cláusulas menores que este valor serão ignoradas"
            )
            
            max_context_chars = st.slider(
                "Máximo de caracteres de contexto",
                min_value=1000,
                max_value=10000,
                value=5000,
                step=500,
                help="Quantidade máxima de texto de contexto a extrair"
            )
            
        # Salvar configurações no session state (exceto widgets com key)
        st.session_state.use_ai_analysis = use_ai_analysis
        st.session_state.ai_model = ai_model
        st.session_state.use_ai_patterns = use_ai_patterns
        st.session_state.pattern_model = pattern_model
        st.session_state.filter_strategy = filter_strategy
        # natural_language_filters não precisa ser salvo pois tem key própria
        st.session_state.filter_ai_model = filter_ai_model
        st.session_state.filter_types = filter_types
        st.session_state.min_clause_length = min_clause_length
        st.session_state.max_context_chars = max_context_chars
    
    # Upload de arquivos
    st.header("📁 Upload dos Documentos")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("📄 Norma Original")
        original_file = st.file_uploader(
            "Escolha o PDF da norma original",
            type="pdf",
            key="original"
        )
        if original_file:
            # Limpar resultados anteriores quando novo arquivo é carregado
            if 'last_original_file' not in st.session_state or st.session_state.last_original_file != original_file.name:
                st.session_state.analysis_completed = False
                st.session_state.df_result = None
                st.session_state.excel_buffer = None
                st.session_state.last_original_file = original_file.name
            st.success(f"✅ Arquivo carregado: {original_file.name}")
    
    with col2:
        st.subheader("📄 Emenda/Errata")
        amendment_file = st.file_uploader(
            "Escolha o PDF da emenda/errata",
            type="pdf",
            key="amendment"
        )
        if amendment_file:
            # Limpar resultados anteriores quando novo arquivo é carregado
            if 'last_amendment_file' not in st.session_state or st.session_state.last_amendment_file != amendment_file.name:
                st.session_state.analysis_completed = False
                st.session_state.df_result = None
                st.session_state.excel_buffer = None
                st.session_state.last_amendment_file = amendment_file.name
            st.success(f"✅ Arquivo carregado: {amendment_file.name}")
    
    # Botão de análise
    if st.button("🚀 Gerar Análise de Gap", type="primary", use_container_width=True):
        if not original_file or not amendment_file:
            st.error("❌ Por favor, carregue ambos os arquivos PDF.")
            return
        
        # Criar diretório temporário
        temp_dir = "temp_uploads"
        os.makedirs(temp_dir, exist_ok=True)
        
        try:
            # Salvar arquivos temporariamente
            original_path = os.path.join(temp_dir, "original.pdf")
            amendment_path = os.path.join(temp_dir, "amendment.pdf")
            
            with open(original_path, "wb") as f:
                f.write(original_file.read())
            
            with open(amendment_path, "wb") as f:
                f.write(amendment_file.read())
            
            # Executar análise com detecção de padrões (se habilitada)
            with st.spinner("🔍 Analisando documentos... Isso pode levar alguns minutos."):
                # Verificar estratégia de filtros
                filter_strategy = st.session_state.get('filter_strategy', 'Combinar com padrões pré-definidos')
                min_clause_length = st.session_state.get('min_clause_length', 30)
                max_context_chars = st.session_state.get('max_context_chars', 5000)
                natural_language_input = st.session_state.get('natural_language_filters', '')
                
                if (filter_strategy == 'Usar apenas filtros com IA' and 
                    natural_language_input and natural_language_input.strip()):
                    # Para filtros apenas com IA, usar análise básica sem padrões específicos
                    # A filtragem será feita depois baseada nos filtros em linguagem natural
                    analyzer = EnhancedGapAnalysisProcessor(min_clause_length=min_clause_length, max_context_chars=max_context_chars)
                    df = analyzer.process_documents(original_path, amendment_path, min_clause_length, max_context_chars=max_context_chars)
                    st.info(f"🎯 Preparando análise para filtros com IA exclusivos (min. {min_clause_length} chars, máx. contexto {max_context_chars} chars)")
                elif (st.session_state.get('use_ai_patterns', False) and 
                      st.session_state.get('pattern_model')):
                    # Usar detecção de padrões com IA + padrões pré-definidos
                    df = extract_clauses_with_ai_patterns(
                        original_path, 
                        amendment_path, 
                        st.session_state.pattern_model
                    )
                    st.info("🤖 Usando padrões pré-definidos + detecção inteligente com IA")
                else:
                    # Usar análise tradicional com padrões pré-definidos (comportamento padrão)
                    analyzer = EnhancedGapAnalysisProcessor(min_clause_length=min_clause_length, max_context_chars=max_context_chars)
                    df = analyzer.process_documents(original_path, amendment_path, min_clause_length, max_context_chars=max_context_chars)
                    st.info(f"📋 Usando padrões pré-definidos do sistema (min. {min_clause_length} chars, máx. contexto {max_context_chars} chars)")
            
            if df is not None and len(df) > 0:
                initial_count = len(df)
                
                # Aplicar filtros com IA conforme estratégia
                if natural_language_input and natural_language_input.strip():
                    filters = [f.strip() for f in natural_language_input.split('\n') if f.strip()]
                    if filters:
                        st.info(f"🤖 Gerando padrões regex com IA para: {', '.join(filters[:3])}{'...' if len(filters) > 3 else ''}")
                        
                        # Gerar padrões regex usando IA
                        try:
                            ai_model = st.session_state.get('filter_ai_model', 'gpt-4o-mini')
                            generator = AIRegexGenerator(ai_model)
                            ai_patterns = generator.generate_regex_patterns(filters)
                            
                            if ai_patterns:
                                st.success(f"✅ Gerados {len(ai_patterns)} padrões regex")
                                
                                # Mostrar padrões gerados (resumo)
                                with st.expander("🔍 Padrões gerados pela IA", expanded=False):
                                    for i, (regex, clause_type, description) in enumerate(ai_patterns, 1):
                                        st.code(f"{i}. {description}\n   Tipo: {clause_type}\n   Regex: {regex}", language="regex")
                                
                                filter_strategy = st.session_state.get('filter_strategy', 'Combinar com padrões pré-definidos')
                                
                                if filter_strategy == 'Usar apenas filtros com IA':
                                    # Usar APENAS os padrões gerados pela IA
                                    analyzer = EnhancedGapAnalysisProcessor(
                                        min_clause_length=min_clause_length,
                                        dynamic_patterns=[(pattern, clause_type) for pattern, clause_type, _ in ai_patterns],
                                        max_context_chars=max_context_chars
                                    )
                                    df = analyzer.process_documents(
                                        original_path, 
                                        amendment_path, 
                                        min_clause_length,
                                        [(pattern, clause_type) for pattern, clause_type, _ in ai_patterns],
                                        max_context_chars
                                    )
                                    st.info(f"🎯 Usando APENAS {len(ai_patterns)} padrões gerados pela IA (min. {min_clause_length} chars)")
                                
                                else:  # Combinar com padrões pré-definidos
                                    # Primeira análise com padrões pré-definidos
                                    initial_count = len(df)
                                    
                                    # Segunda análise com padrões da IA para encontrar cláusulas adicionais
                                    ai_analyzer = EnhancedGapAnalysisProcessor(
                                        min_clause_length=min_clause_length,
                                        dynamic_patterns=[(pattern, clause_type) for pattern, clause_type, _ in ai_patterns],
                                        max_context_chars=max_context_chars
                                    )
                                    ai_df = ai_analyzer.process_documents(
                                        original_path, 
                                        amendment_path, 
                                        min_clause_length,
                                        [(pattern, clause_type) for pattern, clause_type, _ in ai_patterns],
                                        max_context_chars
                                    )
                                    
                                    # Combinar resultados, evitando duplicatas
                                    if not ai_df.empty:
                                        # Identificar cláusulas que são novas (não estão no DataFrame original)
                                        ai_clause_ids = set(ai_df['Clausula'].values)
                                        original_clause_ids = set(df['Clausula'].values)
                                        new_clause_ids = ai_clause_ids - original_clause_ids
                                        
                                        # Adicionar apenas as cláusulas novas
                                        if new_clause_ids:
                                            new_clauses = ai_df[ai_df['Clausula'].isin(new_clause_ids)]
                                            df = pd.concat([df, new_clauses], ignore_index=True)
                                            
                                            st.success(f"📋 Combinado: {initial_count} padrões pré-definidos + {len(new_clauses)} novos da IA = {len(df)} total")
                                        else:
                                            st.info(f"📋 Mantidos {initial_count} resultados (IA não encontrou cláusulas adicionais)")
                                    else:
                                        st.info(f"📋 Mantidos {initial_count} resultados (IA não encontrou cláusulas)")
                            
                            else:
                                st.info("ℹ️ Nenhum padrão foi gerado. Verifique se as descrições estão claras ou configure uma chave de API para melhor desempenho.")
                        
                        except Exception as e:
                            st.error(f"❌ Erro na geração de regex com IA: {e}")
                            st.info("� Usando análise padrão como fallback")
                
                else:
                    if filter_strategy == 'Usar apenas filtros com IA':
                        # Se não há filtros com IA, não retornar nada
                        df = df.iloc[0:0]  # DataFrame vazio
                        st.warning("⚠️ Nenhum filtro com IA especificado. Resultado vazio para estratégia 'Usar apenas filtros com IA'.")
                    else:
                        st.info(f"📋 Usando {initial_count} resultados dos padrões pré-definidos")
                
                # Aplicar filtros por tipo
                if st.session_state.get('filter_types'):
                    df = df[df['Status'].isin(st.session_state.filter_types)]
                    st.info(f"🎛️ Filtrado por tipos: {', '.join(st.session_state.filter_types)}")
                
                # Análise avançada com IA (se habilitada)
                if st.session_state.get('use_ai_analysis', False) and st.session_state.get('ai_model'):
                    with st.spinner("🤖 Executando análise avançada com IA... Isso pode levar mais tempo."):
                        try:
                            df = enhance_dataframe_with_ai(df, st.session_state.ai_model)
                            st.success("✅ Análise com IA concluída!")
                        except Exception as e:
                            st.warning(f"⚠️ Erro na análise com IA: {str(e)}. Continuando com análise básica.")
                
                # Salvar resultado no session state
                st.session_state.df_result = df
                st.session_state.analysis_completed = True
                
                # Criar arquivo Excel
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                excel_buffer = io.BytesIO()
                
                with pd.ExcelWriter(excel_buffer, engine='openpyxl') as writer:
                    df.to_excel(writer, index=False, sheet_name='Gap Analysis')
                    
                    # Ajustar largura das colunas - EXPANDIDO para texto completo
                    worksheet = writer.sheets['Gap Analysis']
                    for column in worksheet.columns:
                        max_length = 0
                        column_letter = column[0].column_letter
                        for cell in column:
                            try:
                                if len(str(cell.value)) > max_length:
                                    max_length = len(str(cell.value))
                            except:
                                pass
                        adjusted_width = min(max_length + 2, 100)  # Aumentado de 50 para 100
                        worksheet.column_dimensions[column_letter].width = adjusted_width
                
                excel_buffer.seek(0)
                st.session_state.excel_buffer = excel_buffer.getvalue()
                
                st.success("✅ Análise concluída com sucesso!")
                
            else:
                st.error("❌ Não foi possível processar os documentos. Verifique se são PDFs válidos.")
        
        except Exception as e:
            st.error(f"❌ Erro durante o processamento: {str(e)}")
        
        finally:
            # Limpar arquivos temporários
            try:
                if os.path.exists(original_path):
                    os.remove(original_path)
                if os.path.exists(amendment_path):
                    os.remove(amendment_path)
                if os.path.exists(temp_dir):
                    os.rmdir(temp_dir)
            except:
                pass
    
    # Mostrar resultados se análise foi concluída (PERSISTENTE)
    if st.session_state.analysis_completed and st.session_state.df_result is not None:
        df = st.session_state.df_result
        
        # Mostrar estatísticas
        st.header("📊 Resultados da Análise")
        
        if 'Clausula_Valida' in df.columns:
            # Estatísticas com IA
            col1, col2, col3, col4 = st.columns(4)
            
            with col1:
                st.metric("Total de Cláusulas", len(df))
            
            with col2:
                valid_clauses = len(df[df['Clausula_Valida'] == '✅ Válida'])
                st.metric("Cláusulas Válidas", valid_clauses)
            
            with col3:
                high_impact = len(df[df.get('Nivel_Impacto', '') == 'Alto'])
                st.metric("Alto Impacto", high_impact)
            
            with col4:
                new_count = len(df[df['Status'] == 'Nova'])
                st.metric("Cláusulas Novas", new_count)
        else:
            # Estatísticas básicas
            col1, col2, col3 = st.columns(3)
            
            with col1:
                st.metric("Total de Cláusulas", len(df))
            
            with col2:
                if 'Status' in df.columns:
                    new_count = len(df[df['Status'] == 'Nova'])
                    st.metric("Cláusulas Novas", new_count)
                else:
                    st.metric("Cláusulas Novas", "N/A")
            
            with col3:
                if 'Status' in df.columns:
                    modified_count = len(df[df['Status'] == 'Modificada'])
                    st.metric("Cláusulas Modificadas", modified_count)
                else:
                    st.metric("Cláusulas Modificadas", "N/A")
        
        # Mostrar preview da tabela
        st.header("👀 Preview dos Resultados")
        st.dataframe(
            df,
            use_container_width=True,
            height=400
        )
        
        # Botão de download (PERSISTENTE)
        if st.session_state.excel_buffer is not None:
            st.header("💾 Download dos Resultados")
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            st.download_button(
                label="⬇️ Baixar Tabela Excel",
                data=st.session_state.excel_buffer,
                file_name=f"gap_analysis_{timestamp}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                key="download_btn"  # Chave única para evitar problemas
            )

if __name__ == "__main__":
    main()
