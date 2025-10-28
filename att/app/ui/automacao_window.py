# att/app/ui/automacao_window.py (CORRIGIDO - Importando módulo automacao_logic)

import FreeSimpleGUI as sg
import threading
import logging
import shutil
from typing import List, Tuple, Optional, Any
from pathlib import Path
import sys
import traceback

# from app.utils import resource_path # Não utilizado neste arquivo
from app.config import ConfigLoader

# --- MODIFICAÇÃO: Importa o módulo ---
# Importa as funções de lógica que vamos precisar
# from app.automacao_logic import (
#     setup_driver,
#     login,
#     processar_um_cnpj,
#     TIMEOUT_PRINCIPAL
# )
from app import automacao_logic # Importa o módulo inteiro
# --- FIM DA MODIFICAÇÃO ---

# Mantém imports do Selenium etc.
from selenium import webdriver
from selenium.webdriver.support.ui import WebDriverWait
from selenium.common.exceptions import WebDriverException
# Importa TIMEOUT_PRINCIPAL diretamente
TIMEOUT_PRINCIPAL = automacao_logic.TIMEOUT_PRINCIPAL


# Handler de logging (sem alterações)
class MultilineLogHandler(logging.Handler):
    def __init__(self, multiline_element: sg.Multiline):
        super().__init__()
        self.multiline = multiline_element
        self.setFormatter(logging.Formatter('[%(asctime)s] %(message)s', '%H:%M:%S'))

    def emit(self, record: logging.LogRecord) -> None:
        try:
            msg = self.format(record)
            if self.multiline and self.multiline.Widget:
                 self.multiline.print(msg, text_color='white', end='\n')
        except Exception:
            traceback.print_exc()
            pass

class AutomacaoWindow:
    """Encapsula a janela de Automação de Linhares (agora interativa)."""

    def __init__(self, config: ConfigLoader, username: str):
        print("[DEBUG] AutomacaoWindow __init__ iniciado.")
        self.config = config
        self.username = username
        self.window: sg.Window | None = None
        self.font_family = self.config.font_family
        self.log_handler: MultilineLogHandler | None = None
        self.logger: Optional[logging.Logger] = None
        self.driver: Optional[webdriver.Chrome] = None
        self.wait: Optional[WebDriverWait] = None
        self.datas_salvas: dict = {}
        self.base_download_path: Optional[Path] = None
        self.final_output_path: Optional[Path] = None
        self._thread_ativa: bool = False
        print("[DEBUG] AutomacaoWindow __init__ concluído.")


    def _build_layout(self) -> List[List[sg.Element]]:
        btn_main = self.config.btn_colors.get('main', {})
        btn_exit = self.config.btn_colors.get('exit', {})
        btn_action = self.config.btn_colors.get('action', {'normal': '#008000', 'hover': '#009900', 'disabled': '#4A4A4A'})

        col_setup = [
            [sg.Text('Login (Usuário):', size=(15, 1), font=(self.font_family, 10)),
             sg.InputText(key='-LOGIN-', font=(self.font_family, 10), expand_x=True)],
            [sg.Text('Senha:', size=(15, 1), font=(self.font_family, 10)),
             sg.InputText(key='-SENHA-', password_char='*', font=(self.font_family, 10), expand_x=True)],
            [sg.HorizontalSeparator()],
            [sg.Text('Data de Início:', size=(15, 1), font=(self.font_family, 10)),
             sg.InputText(key='-DATA_INICIO-', size=(12,1), font=(self.font_family, 10)),
             sg.CalendarButton('Calendário', target='-DATA_INICIO-', format='%d/%m/%Y', font=(self.font_family, 9))],
            [sg.Text('Data de Fim:', size=(15, 1), font=(self.font_family, 10)),
             sg.InputText(key='-DATA_FIM-', size=(12,1), font=(self.font_family, 10)),
             sg.CalendarButton('Calendário', target='-DATA_FIM-', format='%d/%m/%Y', font=(self.font_family, 9))],
            [sg.HorizontalSeparator()],
            [sg.Button('🚀 CONECTAR E INICIAR', key='-START-',
                        font=(self.font_family, 14, 'bold'), size=(35, 2), expand_x=True,
                        button_color=btn_main.get('normal', '#007ACC'),
                        mouseover_colors=btn_main.get('hover', '#0099FF'),
                        disabled_button_color=('#FAFAFA', btn_main.get('disabled', '#4A4A4A')))]
        ]
        col_process = [
            [sg.Text('Datas Salvas:', font=(self.font_family, 10)),
             sg.Text('', key='-DATAS_INFO-', font=(self.font_family, 10, 'bold'), expand_x=True)],
            [sg.HorizontalSeparator()],
            [sg.Text('Próximo CNPJ:', size=(15, 1), font=(self.font_family, 10)),
             sg.InputText(key='-CNPJ_UNICO-', font=(self.font_family, 10), expand_x=True)],
            [sg.Button('▶ PROCESSAR CNPJ', key='-PROCESSAR-',
                        font=(self.font_family, 14, 'bold'), size=(35, 2), expand_x=True,
                        button_color=btn_action.get('normal'),
                        mouseover_colors=btn_action.get('hover'),
                        disabled_button_color=('#FAFAFA', btn_action.get('disabled')))]
        ]
        layout = [
            [sg.Text('Automação Fiscal - NF Linhares', font=(self.font_family, 20, 'bold'), justification='center', expand_x=True, pad=((0,0),(15,10)))],
            [sg.Column(col_setup, key='-COL_SETUP-', visible=True),
             sg.Column(col_process, key='-COL_PROCESS-', visible=False)],
            [sg.VPush()],
            [sg.Text('Progresso:', font=(self.font_family, 12))],
            [sg.Multiline(size=(90, 15), key='-OUTPUT-', background_color='#212121',
                          text_color='#E0E0E0', disabled=True, autoscroll=True,
                          font=(self.font_family, 9), expand_x=True, expand_y=True,
                          reroute_cprint=True)],
            [sg.Push(),
             sg.Button('❌ SAIR', key='-SAIR-',
                       font=(self.font_family, 11, 'bold'),
                       button_color=btn_exit.get('normal', '#C70039'),
                       mouseover_colors=btn_exit.get('hover', '#FF5733'))]
        ]
        return layout

    def run(self) -> None:
        """Exibe a janela de automação e gerencia seu loop de eventos."""
        print("[DEBUG] AutomacaoWindow run() iniciado.")

        layout = self._build_layout()
        try:
            self.window = sg.Window('Automação Linhares', layout, size=(700, 650),
                                    finalize=True, modal=True, resizable=True, icon=self.config.app_icon_path)
            print("[DEBUG] AutomacaoWindow criada com sucesso.")
        except Exception as e:
            print(f"[ERROR] Erro ao criar AutomacaoWindow: {e}")
            traceback.print_exc()
            sg.popup_error(f"Erro ao inicializar a janela de Automação:\n{e}", title="Erro Fatal")
            return

        self._setup_logging()

        try:
            self.base_download_path = self.config.base_path / "temp_downloads_automacao"
            self.final_output_path = self.config.base_path / "Arquivos Fiscais Baixados"
            self.final_output_path.mkdir(parents=True, exist_ok=True)
            print(f"[DEBUG] Pastas de trabalho configuradas:\n  Download: {self.base_download_path}\n  Saída: {self.final_output_path}")
        except Exception as e:
             sg.popup_error(f"Erro ao configurar pastas de trabalho:\n{e}\nVerifique as permissões.", title="Erro de Inicialização")
             if self.window: self.window.close()
             self._cleanup_logging()
             return

        print("[DEBUG] Entrando no loop de eventos da AutomacaoWindow...")
        while True:
            try:
                event, values = self.window.read()
            except Exception as e:
                print(f"[ERROR] Erro durante window.read() em AutomacaoWindow: {e}")
                sg.popup_error(f"Ocorreu um erro na interface de Automação: {e}", title="Erro")
                break

            if event == sg.WIN_CLOSED or event == '-SAIR-':
                print("[DEBUG] Evento de saída recebido em AutomacaoWindow.")
                self._cleanup()
                break

            if event == '-START-' and not self._thread_ativa:
                required_keys = ['-LOGIN-', '-SENHA-', '-DATA_INICIO-', '-DATA_FIM-']
                if not all(values[k] for k in required_keys):
                    sg.popup_error('Todos os campos (Login, Senha e Datas) devem ser preenchidos.')
                    continue
                if self.window: self.window['-OUTPUT-'].update('')
                if self.window: self.window['-START-'].update(disabled=True)
                self._thread_ativa = True
                self.datas_salvas = {
                    "data_inicio": values['-DATA_INICIO-'],
                    "data_fim": values['-DATA_FIM-']
                }
                thread_args = {
                    "login_user": values['-LOGIN-'],
                    "login_pass": values['-SENHA-']
                }
                print("[DEBUG] Iniciando thread _thread_conectar...")
                threading.Thread(
                    target=self._thread_conectar,
                    args=(thread_args,),
                    daemon=True
                ).start()

            if event == '-CONNECT-DONE-':
                print(f"[DEBUG] Evento -CONNECT-DONE- recebido: {values[event]}")
                success, message = values[event]
                self._thread_ativa = False
                if self.window: # Verifica se a janela ainda existe
                    if success:
                        self.window['-COL_SETUP-'].update(visible=False)
                        self.window['-COL_PROCESS-'].update(visible=True)
                        self.window['-DATAS_INFO-'].update(f"{self.datas_salvas['data_inicio']} até {self.datas_salvas['data_fim']}")
                        self.window['-CNPJ_UNICO-'].set_focus()
                        self.window['-PROCESSAR-'].update(disabled=False)
                    else:
                        sg.popup_error(message, title="Erro na Conexão")
                        self.window['-START-'].update(disabled=False)
                        self._cleanup()

            if event == '-PROCESSAR-' and not self._thread_ativa:
                cnpj_input = values['-CNPJ_UNICO-']
                if not cnpj_input:
                    sg.popup_error('O campo CNPJ deve ser preenchido.')
                    continue
                if self.window: self.window['-PROCESSAR-'].update(disabled=True)
                self._thread_ativa = True
                print(f"[DEBUG] Iniciando thread _thread_processar_cnpj para CNPJ: {cnpj_input}")
                threading.Thread(
                    target=self._thread_processar_cnpj,
                    args=(cnpj_input,),
                    daemon=True
                ).start()

            if event == '-PROCESS-DONE-':
                print(f"[DEBUG] Evento -PROCESS-DONE- recebido: {values[event]}")
                self._thread_ativa = False
                if self.window: # Verifica se a janela ainda existe
                    self.window['-PROCESSAR-'].update(disabled=False)
                    self.window['-CNPJ_UNICO-'].update('')
                    self.window['-CNPJ_UNICO-'].set_focus()
                    success, message = values[event]
                    if not success:
                        sg.popup_error(message, title="Erro no Processamento")

        print("[DEBUG] Saindo do loop de eventos da AutomacaoWindow.")
        self._cleanup_logging()
        if self.window:
             self.window.close()
        self.window = None

    def _setup_logging(self) -> None:
        """Configura o logger para enviar para a interface."""
        if self.window is None:
            print("[WARN] Janela não inicializada ao configurar logging em AutomacaoWindow.")
            return

        print("[DEBUG] Configurando logger para AutomacaoWindow...")
        self.logger = logging.getLogger('automacao_linhares')
        self.logger.setLevel(logging.INFO)
        self.logger.propagate = False

        for handler in self.logger.handlers[:]:
             self.logger.removeHandler(handler)
        self.log_handler = None

        self.log_handler = MultilineLogHandler(self.window['-OUTPUT-'])
        self.logger.addHandler(self.log_handler)
        print("[DEBUG] Logger para AutomacaoWindow configurado.")


    def _cleanup_logging(self) -> None:
        """Remove o handler da interface do logger."""
        print("[DEBUG] Limpando logger da AutomacaoWindow...")
        if self.logger and self.log_handler:
            self.logger.removeHandler(self.log_handler)
            self.log_handler = None
            print("[DEBUG] Handler do logger removido.")


    def _thread_conectar(self, thread_args: dict) -> None:
        """Thread para configurar o driver e fazer login."""
        print("[DEBUG] Thread _thread_conectar iniciada.")
        if self.window is None or self.logger is None:
            print("[ERROR] _thread_conectar: Janela ou logger não disponíveis.")
            if self.window: self.window.write_event_value('-CONNECT-DONE-', (False, "Erro interno: Janela/Logger não inicializado."))
            return

        try:
            if self.base_download_path and self.base_download_path.exists():
                self.logger.info(">>> Limpando pasta temporária de downloads...")
                shutil.rmtree(self.base_download_path)
            if self.base_download_path:
                 self.base_download_path.mkdir(exist_ok=True)
            if self.final_output_path:
                 self.final_output_path.mkdir(parents=True, exist_ok=True)

            # --- MODIFICAÇÃO: Acessa via módulo ---
            self.driver = automacao_logic.setup_driver(str(self.base_download_path))
            self.wait = WebDriverWait(self.driver, TIMEOUT_PRINCIPAL) # WebDriverWait não precisa de prefixo
            automacao_logic.login(self.driver, self.wait, thread_args["login_user"], thread_args["login_pass"])
            # --- FIM DA MODIFICAÇÃO ---

            if self.window: self.window.write_event_value('-CONNECT-DONE-', (True, "Conectado com sucesso"))
            print("[DEBUG] Thread _thread_conectar concluída com sucesso.")

        except Exception as e:
            if self.logger: self.logger.exception("Erro não capturado na thread de conexao.")
            error_msg = f"Erro ao conectar: {str(e) or type(e).__name__}"
            if self.window: self.window.write_event_value('-CONNECT-DONE-', (False, error_msg))
            self._cleanup()


    def _thread_processar_cnpj(self, cnpj_input: str) -> None:
        """Thread para processar um único CNPJ."""
        print(f"[DEBUG] Thread _thread_processar_cnpj iniciada para: {cnpj_input}")
        if self.window is None or self.driver is None or self.wait is None or self.logger is None or self.final_output_path is None or self.base_download_path is None:
            print("[ERROR] _thread_processar_cnpj: Dependências não inicializadas.")
            if self.window: self.window.write_event_value('-PROCESS-DONE-', (False, "Erro interno: Dependências não inicializadas."))
            return

        try:
            # --- MODIFICAÇÃO: Acessa via módulo ---
            success, message = automacao_logic.processar_um_cnpj(
                driver=self.driver,
                wait=self.wait,
                cnpj_doc=cnpj_input,
                data_inicio=self.datas_salvas["data_inicio"],
                data_fim=self.datas_salvas["data_fim"],
                base_download_path_str=str(self.base_download_path),
                final_output_path_obj=self.final_output_path
            )
            # --- FIM DA MODIFICAÇÃO ---
            if self.window: self.window.write_event_value('-PROCESS-DONE-', (success, message))
            print(f"[DEBUG] Thread _thread_processar_cnpj concluída: success={success}")

        except Exception as e:
            if self.logger: self.logger.exception("Erro não capturado na thread de processamento.")
            error_msg = f"Erro inesperado: {str(e) or type(e).__name__}"
            if self.window: self.window.write_event_value('-PROCESS-DONE-', (False, error_msg))


    def _cleanup(self) -> None:
        """Fecha o driver e limpa a pasta temp, se possível."""
        print("[DEBUG] Iniciando _cleanup...")
        logger_to_use = self.logger if self.logger else logging.getLogger()

        if self.driver:
            try:
                self.driver.quit()
                logger_to_use.info(">>> Navegador fechado.")
            except WebDriverException as e:
                 logger_to_use.warning(f"Erro ao fechar o navegador (pode já estar fechado): {e}")
            except Exception as e:
                logger_to_use.error(f"Erro inesperado ao fechar o driver: {e}")
            finally:
                 self.driver = None
                 self.wait = None
                 print("[DEBUG] Driver e Wait definidos como None.")

        if self.base_download_path and self.base_download_path.exists():
            try:
                shutil.rmtree(self.base_download_path)
                logger_to_use.info(">>> Pasta temporária limpa.")
            except Exception as e:
                logger_to_use.warning(f"Não foi possível limpar a pasta temporária {self.base_download_path}: {e}")
        print("[DEBUG] _cleanup concluído.")