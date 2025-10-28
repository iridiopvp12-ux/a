# att/app/ui/empresa_cadastro_window.py

import FreeSimpleGUI as sg
import sys
from typing import TYPE_CHECKING, Any, Optional

# --- Importa a lógica e o ConfigLoader ---
try:
    from app import empresa_logic
    from app.config import ConfigLoader
except (ModuleNotFoundError, ImportError):
    print("Aviso: Importando 'empresa_logic' ou 'ConfigLoader' de forma não padrão.")
    try:
        import empresa_logic # type: ignore
        from config import ConfigLoader # type: ignore
    except ImportError:
        sg.popup_error("Erro fatal: Não foi possível carregar 'empresa_logic' ou 'ConfigLoader'.")
        sys.exit(1)

if TYPE_CHECKING:
    from app.config import ConfigLoader


def atualizar_tabela(window: sg.Window, config: 'ConfigLoader', search_term: str = ""):
    """Busca os dados no banco (com filtro) e atualiza a tabela na tela."""
    try:
        empresas_list = empresa_logic.listar_todas_empresas(config.db_empresas_path, search_term) 
        window['-TABELA_EMPRESAS-'].update(values=empresas_list) 
    except Exception as e:
        sg.popup_error(f"Erro ao carregar empresas:\n{e}")

def limpar_e_resetar_form(window: sg.Window):
    """Limpa os campos de input, checkboxes e reseta os botões para 'novo cadastro'."""
    window['-CNPJ-'].update('', disabled=False) 
    window['-RAZAO-'].update('')
    
    window['-REGRA_APROVEITAR_ICMS-'].update(False)
    window['-REGRA_IGNORAR_CANCELADAS-'].update(False)
    
    window['-SALVAR-'].update('Salvar Empresa') 
    window['-EXCLUIR-'].update(disabled=True)    
    window['-TABELA_EMPRESAS-'].update(select_rows=[]) 
    
    window['-CNPJ-'].set_focus()


def carregar_empresa_para_edicao(window: sg.Window, config: 'ConfigLoader', cnpj: str, razao: str):
    """Busca regras da empresa e preenche o formulário para edição."""
    try:
        regras_dict = empresa_logic.obter_regras_empresa(config.db_empresas_path, cnpj) or {}
        
        window['-CNPJ-'].update(cnpj, disabled=True) 
        window['-RAZAO-'].update(razao)
        
        window['-REGRA_APROVEITAR_ICMS-'].update(regras_dict.get('aproveitar_icms', False))
        window['-REGRA_IGNORAR_CANCELADAS-'].update(regras_dict.get('ignorar_canceladas', False))
        
        window['-SALVAR-'].update('Atualizar Empresa')
        window['-EXCLUIR-'].update(disabled=False) 

    except Exception as e:
        sg.popup_error(f"Erro ao carregar dados da empresa '{cnpj}':\n{e}")
        limpar_e_resetar_form(window)


def create_window(config: 'ConfigLoader'):
    try:
        theme = config.theme_name
        font_family = config.font_family
        sg.theme(theme)
    except Exception:
        sg.theme('DarkBlue') 
        font_family = 'Segoe UI'

    font_std = (font_family, 10)
    font_bold = (font_family, 11, 'bold')
    font_frame = (font_family, 12, 'bold')

    layout_regras = [
        [sg.Checkbox('Aproveitar ICMS de frete (Sim/Não)?', key='-REGRA_APROVEITAR_ICMS-', font=font_std)],
        [sg.Checkbox('Ignorar Notas Fiscais Canceladas?', key='-REGRA_IGNORAR_CANCELADAS-', font=font_std)],
    ]
    
    layout_cadastro = [
        [sg.Text('CNPJ:', size=(10, 1), font=font_std), sg.Input(key='-CNPJ-', size=(20, 1), font=font_std)],
        [sg.Text('Razão Social:', size=(10, 1), font=font_std), sg.Input(key='-RAZAO-', size=(40, 1), font=font_std)],
        [sg.HSeparator()],
        [sg.Frame('Regras de Automação', layout_regras, font=font_frame)],
        [sg.Button('Salvar Empresa', key='-SALVAR-', font=font_std), 
         sg.Button('Limpar Campos', key='-LIMPAR-', font=font_std)]
    ]
    
    layout_lista_empresas = [
        [sg.Text('Buscar (CNPJ ou Razão):', font=font_std), 
         sg.Input(key='-BUSCA-', expand_x=True, enable_events=True, font=font_std),
         sg.Button('Buscar', key='-BUSCAR-', font=font_std),
         sg.Button('Limpar', key='-LIMPAR_BUSCA-', font=font_std)],
        [sg.Table(
            values=[], headings=['CNPJ', 'Razão Social'], key='-TABELA_EMPRESAS-',
            display_row_numbers=False, auto_size_columns=False, col_widths=[18, 40],
            justification='left', expand_x=True, expand_y=True, font=font_std,
            enable_events=True, 
            select_mode=sg.TABLE_SELECT_MODE_BROWSE 
        )],
        [sg.Push(), 
         sg.Button('Atualizar Lista', key='-ATUALIZAR-', font=font_std), 
         sg.Button('Excluir Selecionada', key='-EXCLUIR-', font=font_std, 
                   button_color=('white', '#DC3545'), disabled=True)] 
    ]

    layout = [
        [sg.Frame('Cadastrar/Editar Empresa', layout_cadastro, vertical_alignment='top', font=font_bold),
         sg.Frame('Empresas Salvas', layout_lista_empresas, expand_x=True, expand_y=True, font=font_bold)]
    ]

    window = sg.Window('Gestão de Empresas e Regras', layout, resizable=True, finalize=True, modal=True,
                       icon=config.app_icon_path, size=(800, 450)) 
    
    try:
        empresa_logic.inicializar_banco(config.db_empresas_path)
    except Exception as e:
         sg.popup_error(f"Erro CRÍTICO ao inicializar banco de dados de empresas:\n{e}", title="Erro DB")
         window.close() 
         return None 

    return window

def main(config: 'ConfigLoader'): 
    window = create_window(config)
    
    if window is None: 
        return

    atualizar_tabela(window, config)
    selected_cnpj: Optional[str] = None 

    while True:
        event, values = window.read()
        
        if event == sg.WIN_CLOSED:
            break
            
        if event == '-SALVAR-':
            cnpj = values['-CNPJ-'] 
            razao = values['-RAZAO-']
            
            if not cnpj or not razao:
                sg.popup_error('Erro: CNPJ e Razão Social são obrigatórios.')
                continue

            regras_dict = {
                'aproveitar_icms': values['-REGRA_APROVEITAR_ICMS-'],
                'ignorar_canceladas': values['-REGRA_IGNORAR_CANCELADAS-'],
            }
            
            try:
                empresa_logic.salvar_empresa(config.db_empresas_path, cnpj, razao, regras_dict) 
                
                msg = 'Empresa atualizada com sucesso.' if selected_cnpj else 'Empresa salva com sucesso.'
                sg.popup('Sucesso!', msg)
                
                selected_cnpj = None 
                limpar_e_resetar_form(window)
                atualizar_tabela(window, config, values['-BUSCA-']) 
            except Exception as e:
                sg.popup_error(f'Erro ao salvar no banco:\n{e}')

        if event == '-TABELA_EMPRESAS-':
            selected_indices = values['-TABELA_EMPRESAS-']
            if selected_indices:
                try:
                    selected_row_index = selected_indices[0]
                    # <-- CORREÇÃO APLICADA AQUI -->
                    table_data = window['-TABELA_EMPRESAS-'].Values # Usar .Values em vez de .get()
                    # <-- FIM DA CORREÇÃO -->
                    selected_row = table_data[selected_row_index]
                    cnpj, razao = selected_row[0], selected_row[1]
                    
                    selected_cnpj = cnpj 
                    carregar_empresa_para_edicao(window, config, cnpj, razao)
                except IndexError:
                    print("Erro de índice ao selecionar linha. Tabela pode estar vazia ou atualizando.")
                    selected_cnpj = None
                    limpar_e_resetar_form(window)
                except Exception as e:
                     sg.popup_error(f"Erro ao carregar empresa: {e}")
                     selected_cnpj = None
                     limpar_e_resetar_form(window)

        if event == '-EXCLUIR-':
            if not selected_cnpj:
                sg.popup_error("Nenhuma empresa selecionada para exclusão.")
                continue
                
            if sg.popup_yes_no(f"Tem certeza que deseja EXCLUIR a empresa:\n\nCNPJ: {selected_cnpj}\n\nEsta ação não pode ser desfeita.", title="Confirmar Exclusão") == 'Yes':
                try:
                    empresa_logic.delete_empresa(config.db_empresas_path, selected_cnpj)
                    sg.popup_ok("Empresa excluída com sucesso.")
                    selected_cnpj = None
                    limpar_e_resetar_form(window)
                    atualizar_tabela(window, config, values['-BUSCA-']) 
                except Exception as e:
                    sg.popup_error(f"Erro ao excluir empresa:\n{e}")

        if event == '-BUSCAR-' or (event == '-BUSCA-' and values['-BUSCA-']): 
            search_term = values['-BUSCA-']
            atualizar_tabela(window, config, search_term)

        if event == '-LIMPAR_BUSCA-':
            window['-BUSCA-'].update('')
            atualizar_tabela(window, config) 

        if event == '-LIMPAR-':
            selected_cnpj = None 
            limpar_e_resetar_form(window)

        if event == '-ATUALIZAR-':
            atualizar_tabela(window, config, values['-BUSCA-']) 

    window.close()