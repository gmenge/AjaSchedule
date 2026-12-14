import re

LOCALES = {
    "pt_BR": {
        # Seleção IP Matriz
        "ip_title": "AjaSchedule - Configuração da Matriz",
        "ip_instruction": "Informe o IP (ou nome) da Matriz:",
        "btn_save_continue": "Salvar e Continuar",
        "ip_warning_empty": "O IP não pode ficar em branco!",
        "warning_title": "Aviso",

        # Validação e Alteração de IP
        "lbl_source_single": "Origem",
        "lbl_destination_single": "Destino",
        "title_edit_selected": "EDITAR SELEÇÃO - {type} [{num:02d}]",
        "msg_select_item_edit_type": "Por favor, selecione um agendamento na lista para editar.",
        "msg_invalid_ip_title": "IP Inválido",
        "msg_invalid_ip_text": "Endereço inválido. Use um IP ou nome de host, com porta opcional (ex.: 192.168.0.2 ou 192.168.0.2:8080).",
        "msg_ip_updated_success": "Endereço IP da Matriz atualizado com sucesso!",
        "msg_success_title": "Sucesso",
        "lbl_current_ip": "IP Atual:",
        "log_ip_changed": "IP da Matriz alterado de {old} para {new}",

        # Rótulos Padrão de Fábrica (Entradas / Saídas)
        "default_input_label": "Origem {num}",
        "default_output_label": "Destino {num}",

        # Logs do Sistema e Conexão
        "status_connection_error": "Erro de Conexão",
        "msg_connection_alert_title": "Erro de Conexão",
        "msg_connection_alert_text": "Falha ao conectar à Matriz no IP {ip}.",
        "msg_check_cable": "Verifique o cabo de rede ou o endereço configurado.",
        "log_initialized": "Sistema inicializado.",
        "log_conn_failed": "Falha ao conectar com a Matriz no IP {ip}.",
        "log_init_app": "Sistema inicializado e pronto.",
        "log_init_testing_conn": "Testando conexão com a Matriz no IP {ip}...",
        "log_init_conn_success": "Conectado com sucesso à Matriz ({ip}).",
        "log_init_conn_status": "Resposta da Matriz ({ip}): Status HTTP {status}.",
        "log_init_conn_timeout": "Falha de CONEXÃO com a Matriz ({ip}): tempo limite esgotado. Verifique o cabo de rede e o endereço.",
        "log_init_conn_failed": "Falha de CONEXÃO com a Matriz ({ip}): rede inacessível ({err}).",
        "log_save_agendamentos_failed": "Falha ao salvar agendamentos.",
        "log_status_check_failed": "Falha ao consultar estado do Destino [{dest}].",
        "log_conn_unreachable": "Matriz no IP {ip} está inacessível na rede.",
        "log_time_at": "às",
        
        # Logs de Ações de Agendamento
        "status_done_manual": "Executado manualmente",
        "err_http_switch": "Erro HTTP {code} ao comutar Destino [{dest:02d}].",
        "err_connection_switch": "Falha de CONEXÃO ao comutar: Matriz no IP {ip} inacessível.",
        "log_routine_updated": "Rotina atualizada: Destino [{dest_new}] <- Origem [{src_new}] {time_at} {time_new}",
        "log_routine_added": "Rotina criada: Destino [{dest}] <- Origem [{src}] {time_at} {time}",
        "log_routine_deleted": "Rotina removida: Destino [{dest}]",
        "log_routine_removed": "Rotina removida: Destino [{dest}] <- Origem [{src}]",
        "log_single_event_removed": "Evento removido: Destino [{dest}] <- Origem [{src}]",
        "log_routine_executed": "Comutação executada com sucesso: Destino [{dest}] <- Origem [{src}]",
        
        # Interface Geral e Alertas
        "lbl_event_date": "Data do Evento (DD/MM/AAAA):",
        "msg_select_item_title": "Atenção",
        "msg_select_item_edit": "Por favor, selecione um agendamento na lista para editar.",
        "msg_select_item_delete": "Por favor, selecione um agendamento na lista para excluir.",
        "msg_select_item_run": "Por favor, selecione um agendamento na lista para executar.",
        "msg_confirm_delete_title": "Confirmar Exclusão",
        "msg_confirm_delete_text": "Tem certeza que deseja excluir o agendamento selecionado?",
        "app_title": "Agendador KUMO 64x64",
        "btn_cancel": "CANCELAR",
        "btn_confirm": "CONFIRMAR",
        "btn_save": "SALVAR",
        
        # Abas
        "tab_schedule": "Agendar Trocas",
        "tab_monitor": "Monitoramento em Tempo Real",
        "tab_logs": "Logs do Sistema",
        "tab_config": "Configurações",
        
        # Formulário de Agendamento
        "frame_new_schedule": "NOVO AGENDAMENTO DE ROTINA",
        "lbl_destination": "Destino:",
        "lbl_source": "Origem:",
        "lbl_frequency": "Frequência:",
        "lbl_time": "Horário:",
        "btn_now": "AGORA",
        "btn_add_schedule_action": "+ AGENDAR",
        "unit_hours": "h",
        "unit_minutes": "min",
        "placeholder_select_destination": "Selecione Destino...",
        "placeholder_select_source": "Selecione Origem...",
        
        # Popups de Frequência e Dias
        "title_freq_popup": "Selecionar Frequência / Dias",
        "header_freq_routine": "FREQUÊNCIA DA ROTINA",
        "radio_recurring_days": "Dias Recorrentes",
        "radio_single_date": "Data Única",
        "btn_confirm_freq": "CONFIRMAR FREQUÊNCIA",
        "title_select_days": "Selecionar Dias",
        "header_select_days": "SELECIONE OS DIAS DA SEMANA",
        
        # Popups de Seleção Geral (Origem, Destino, Hora, Minuto)
        "lbl_filter": "Filtrar:",
        "btn_confirm_selection": "CONFIRMAR SELEÇÃO",
        "title_select_destination": "Selecionar Destino",
        "header_select_destination": "SELECIONE O DESTINO",
        "title_select_source": "Selecionar Origem",
        "header_select_source": "SELECIONE A ORIGEM",
        "title_select_hour": "Selecionar Hora",
        "header_select_hour": "SELECIONE A HORA",
        "unit_hours_plural": "Horas",
        "title_select_minute": "Selecionar Minuto",
        "header_select_minute": "SELECIONE O MINUTO",
        "unit_minutes_plural": "Minutos",
        
        # Frequências e Dias
        "freq_everyday": "Todos os Dias",
        "freq_every_day": "Todos os Dias",
        "freq_once": "Apenas Uma Vez",
        "day_monday": "Segunda-feira",
        "day_tuesday": "Terça-feira",
        "day_wednesday": "Quarta-feira",
        "day_thursday": "Quinta-feira",
        "day_friday": "Sexta-feira",
        "day_saturday": "Sábado",
        "day_sunday": "Domingo",

        # Mapeamento Numérico dos Dias (Index 0-6)
        "day_0": "Segunda-feira",
        "day_1": "Terça-feira",
        "day_2": "Quarta-feira",
        "day_3": "Quinta-feira",
        "day_4": "Sexta-feira",
        "day_5": "Sábado",
        "day_6": "Domingo",
        
        # Siglas dos Dias (Exibição Curta)
        "day_mon_short": "seg",
        "day_tue_short": "ter",
        "day_wed_short": "qua",
        "day_thu_short": "qui",
        "day_fri_short": "sex",
        "day_sat_short": "sab",
        "day_sun_short": "dom",
        
        # Tabela e Status
        "btn_add_schedule": "ADICIONAR AGENDAMENTO",
        "btn_save_changes": "SALVAR ALTERAÇÕES",
        "btn_cancel_edit": "CANCELAR EDIÇÃO",
        "col_id": "#",
        "col_destination": "Destino (Saída Matriz)",
        "col_source": "Origem (Entrada Matriz)",
        "col_frequency": "Frequência / Data",
        "col_time": "Horário",
        "col_status": "Status",
        "status_waiting_time": "AGUARDANDO HORÁRIO",
        "status_executed": "EXECUTADO",
        "status_disabled": "DESATIVADO",
        "btn_remove_selected": "REMOVER SELECIONADO",
        "btn_edit_selected": "EDITAR SELECIONADO",
        "btn_run_now": "EXECUTAR SELECIONADO AGORA",
        "footer_engineering_team": "Desenvolvido por Gabriel Menge",
        
        # Aba Real-Time Monitoring
        "rt_panel_title": "PAINEL DE MONITORAÇÃO DE ROTINAS DA MATRIZ",
        "rt_destination_prefix": "DESTINO",
        "rt_status_waiting": "AGUARDANDO",
        "rt_status_executed": "EXECUTADO",
        "rt_no_schedules_msg": "Nenhum destino possui rotinas agendadas no momento.",

        # Aba Configurações (Settings)
        "settings_net_config_title": "Configuração de Rede (Matriz AJA KUMO)",
        "settings_ip_label": "Endereço IP da Matriz:",
        "settings_btn_save_ip": "SALVAR",
        "settings_ip_in_use": "IP Atual em Uso:",
        "settings_inputs_title": "Gerenciamento de Entradas (Origens)",
        "settings_inputs_list": "Lista de Origens (1 a 64):",
        "settings_outputs_title": "Gerenciamento de Saídas (Destinos)",
        "settings_outputs_list": "Lista de Destinos (1 a 64):",
        "settings_filter_placeholder": "Filtrar:",
        "settings_btn_edit_label": "Editar Rótulo",
        "settings_language_label": "Idioma do Sistema / Language:",
        
        # Chaves de Edição de Rótulos
        "lbl_list_64_pattern": "Lista (Portas 01 a 64):",
        "btn_edit_label": "Editar Rótulo",
        "title_edit_label": "Editar Nome do Rótulo",
        "lbl_new_label_name": "Novo Nome para o Rótulo:",
        "msg_label_updated_title": "Sucesso",
        "msg_label_updated_text": "Rótulo atualizado com sucesso!",

        # Chaves adicionadas na revisão do agendador
        "error": "Erro",
        "warning": "Aviso",
        "success": "Sucesso",
        "titulo_erro": "Erro",
        "label_destination": "Destino",
        "label_source": "Origem",
        "label_ip_in_use": "IP em uso",
        "type_recurrent": "recorrente",
        "log_scheduled_auto": "AGENDADO",
        "log_forced_manual": "MANUAL",
        "log_previous_state": "Estado anterior",
        "log_new_state": "Novo estado",
        "log_ip_save_error": "Falha ao salvar o IP: {err}",
        "msg_ip_save_failed": "Não foi possível salvar o IP",
        "msg_matrix_failure": "Falha na Matriz",
        "status_done_today": "EXECUTADO HOJE",
        "status_server_error": "ERRO NA MATRIZ",
        "status_unknown": "desconhecido",
        "log_switch_retried": "Comutação concluída após {n} tentativas.",
        "err_switch_not_confirmed": "A Matriz respondeu, mas o Destino [{dest:02d}] continua na Origem {got} (esperado: {src}).",
        "msg_invalid_date": "Data inválida: '{data}'. Use AAAA-MM-DD ou DD/MM/AAAA.",
        "msg_no_days_selected": "Selecione pelo menos um dia da semana.",
        "ip_password_label": "Senha da Matriz (deixe em branco se não houver):",
        "settings_password_label": "Senha:",
        "settings_conn_testing": "Testando conexão...",
        "settings_conn_ok": "● Conectado",
        "settings_conn_auth": "● Falha de autenticação",
        "settings_conn_fail": "● Sem conexão",
        "settings_conn_http": "● Resposta inesperada (HTTP {status})",
        "log_auth_required": "Falha de AUTENTICAÇÃO na Matriz ({ip}): a matriz exige senha e nenhuma está configurada. Informe a senha em Configurações.",
        "log_auth_rejected": "Falha de AUTENTICAÇÃO na Matriz ({ip}): a senha configurada foi recusada. Verifique a senha em Configurações.",
        "log_password_changed": "Senha da Matriz alterada.",
        "log_password_removed": "Senha da Matriz removida.",
        "log_password_unreadable": "A senha da Matriz salva não pôde ser lida (config.json de outro computador ou usuário?). Informe a senha novamente em Configurações.",
        "status_auth_error": "Erro de Autenticação",
        "err_auth_switch_required": "Falha de AUTENTICAÇÃO ao comutar o Destino [{dest:02d}]: a Matriz ({ip}) exige senha e nenhuma está configurada.",
        "err_auth_switch_rejected": "Falha de AUTENTICAÇÃO ao comutar o Destino [{dest:02d}]: a Matriz ({ip}) recusou a senha configurada.",
        "msg_auth_alert_title": "Falha de Autenticação",
        "msg_auth_required_text": "A Matriz em {ip} exige senha e nenhuma está configurada.\n\nInforme a senha na aba Configurações.",
        "msg_auth_rejected_text": "A Matriz em {ip} recusou a senha configurada.\n\nVerifique a senha na aba Configurações.",
        "msg_check_title": "Verificação da Matriz",
        "msg_check_save_anyway": "{problema}\n\nSalvar mesmo assim?",
        "msg_date_in_past": "A data {data} às {hora} já passou; o evento nunca seria executado.",
        "msg_conflict_title": "Conflito de horário",
        "msg_conflict_text": "Já existe agendamento para o destino {dest} neste horário e dia:\n\n{lista}\n\nSalvar mesmo assim?",
        "msg_schedule_not_found": "O agendamento em edição não existe mais (pode ter sido executado ou removido). Nada foi alterado.",
        "msg_schedule_save_error": "Falha ao processar o agendamento:",
        "msg_schedules_save_failed": "Não foi possível salvar os agendamentos no disco. As alterações podem se perder ao fechar o programa.",
        "msg_schedules_corrupted_title": "Agendamentos não carregados",
        "msg_schedules_corrupted_text": "O arquivo agendamentos.json estava danificado e não pôde ser lido. Uma cópia foi preservada em:\n{backup}\n\nO programa abriu sem agendamentos.",
        "msg_confirm_delete_many": "Tem certeza que deseja excluir os {n} agendamentos selecionados?",
        "msg_language_restart": "Idioma salvo. Feche e abra o AjaSchedule novamente para aplicar.",
        "msg_language_save_failed": "Não foi possível salvar o idioma.",
        "msg_already_running": "O AjaSchedule já está aberto neste computador.",
        "status_failed": "FALHOU",
    },
    "en_US": {
        # Matrix IP Selection
        "lbl_source_single": "Source",
        "lbl_destination_single": "Destination",
        "title_edit_selected": "EDIT SELECTED - {type} [{num:02d}]",
        "msg_select_item_edit_type": "Please select a schedule from the list to edit.",
        "ip_title": "AjaSchedule - Router Setup",
        "ip_instruction": "Enter the Router IP address (or host name):",
        "btn_save_continue": "Save & Continue",
        "ip_warning_empty": "IP address cannot be empty!",
        "warning_title": "Warning",

        # IP Validation & Change
        "msg_invalid_ip_title": "Invalid IP",
        "msg_invalid_ip_text": "Invalid address. Use an IP or host name, with an optional port (e.g. 192.168.0.2 or 192.168.0.2:8080).",
        "msg_ip_updated_success": "Matrix IP address updated successfully!",
        "msg_success_title": "Success",
        "lbl_current_ip": "Current IP:",
        "log_ip_changed": "Matrix IP changed from {old} to {new}",

        # Factory Default Labels (Inputs / Outputs)
        "default_input_label": "Source {num}",
        "default_output_label": "Destination {num}",

        # System Logs & Connection
        "msg_connection_alert_title": "Connection Error",
        "msg_connection_alert_text": "Failed to connect to Matrix at IP {ip}.",
        "msg_check_cable": "Please check the network cable or configured IP address.",
        "log_initialized": "System initialized.",
        "log_conn_failed": "Failed to connect to Matrix at IP {ip}.",
        "log_init_app": "System initialized and ready.",
        "log_init_testing_conn": "Testing connection with Matrix at IP {ip}...",
        "log_init_conn_success": "Successfully connected to Matrix ({ip}).",
        "log_init_conn_status": "Matrix response ({ip}): HTTP Status {status}.",
        "log_init_conn_timeout": "CONNECTION failure with the Matrix ({ip}): timed out. Check the network cable and address.",
        "log_init_conn_failed": "CONNECTION failure with the Matrix ({ip}): network unreachable ({err}).",
        "log_save_agendamentos_failed": "Failed to save schedules.",
        "log_status_check_failed": "Failed to query status for Destination [{dest}].",
        "log_conn_unreachable": "Matrix at IP {ip} is unreachable on the network.",
        "log_time_at": "at",

        # Schedule Actions Logs
        "status_done_manual": "Manually executed",
        "status_connection_error": "Connection Error",
        "err_http_switch": "HTTP Error {code} switching Destination [{dest:02d}].",
        "err_connection_switch": "CONNECTION failure while switching: Matrix at IP {ip} unreachable.",
        "log_routine_updated": "Routine updated: Destination [{dest_new}] <- Source [{src_new}] {time_at} {time_new}",
        "log_routine_added": "Routine created: Destination [{dest}] <- Source [{src}] {time_at} {time}",
        "log_routine_deleted": "Routine removed: Destination [{dest}]",
        "log_routine_removed": "Routine removed: Destination [{dest}] <- Source [{src}]",
        "log_single_event_removed": "Event removed: Destination [{dest}] <- Source [{src}]",
        "log_routine_executed": "Switch executed successfully: Destination [{dest}] <- Source [{src}]",

        # General UI & Alerts
        "lbl_event_date": "Event Date (DD/MM/YYYY):",
        "msg_select_item_title": "Warning",
        "msg_select_item_edit": "Please select a schedule from the list to edit.",
        "msg_select_item_delete": "Please select a schedule from the list to delete.",
        "msg_select_item_run": "Please select a schedule from the list to run.",
        "msg_confirm_delete_title": "Confirm Deletion",
        "msg_confirm_delete_text": "Are you sure you want to delete the selected schedule?",
        "app_title": "KUMO 64x64 Scheduler",
        "btn_cancel": "CANCEL",
        "btn_confirm": "CONFIRM",
        "btn_save": "SAVE",
        
        # Tabs
        "tab_schedule": "Schedule Switches",
        "tab_monitor": "Real-Time Monitoring",
        "tab_logs": "System Logs",
        "tab_config": "Settings",
        
        # Schedule Form
        "frame_new_schedule": "NEW ROUTINE SCHEDULE",
        "lbl_destination": "Destination:",
        "lbl_source": "Source:",
        "lbl_frequency": "Frequency:",
        "lbl_time": "Time:",
        "btn_now": "NOW",
        "btn_add_schedule_action": "+ SCHEDULE",
        "unit_hours": "h",
        "unit_minutes": "min",
        "placeholder_select_destination": "Select Destination...",
        "placeholder_select_source": "Select Source...",
        
        # Frequency Popups & Days
        "title_freq_popup": "Select Frequency / Days",
        "header_freq_routine": "ROUTINE FREQUENCY",
        "radio_recurring_days": "Recurring Days",
        "radio_single_date": "Single Date",
        "btn_confirm_freq": "CONFIRM FREQUENCY",
        "title_select_days": "Select Days",
        "header_select_days": "SELECT DAYS OF THE WEEK",
        
        # General Selection Popups (Source, Destination, Hour, Minute)
        "lbl_filter": "Filter:",
        "btn_confirm_selection": "CONFIRM SELECTION",
        "title_select_destination": "Select Destination",
        "header_select_destination": "SELECT DESTINATION",
        "title_select_source": "Select Source",
        "header_select_source": "SELECT SOURCE",
        "title_select_hour": "Select Hour",
        "header_select_hour": "SELECT HOUR",
        "unit_hours_plural": "Hours",
        "title_select_minute": "Select Minute",
        "header_select_minute": "SELECT MINUTE",
        "unit_minutes_plural": "Minutes",
        
        # Frequencies and Days
        "freq_everyday": "Every Day",
        "freq_every_day": "Every Day",
        "freq_once": "Once Only",
        "day_monday": "Monday",
        "day_tuesday": "Tuesday",
        "day_wednesday": "Wednesday",
        "day_thursday": "Thursday",
        "day_friday": "Friday",
        "day_saturday": "Saturday",
        "day_sunday": "Sunday",

        # Numerical Days Mapping (Index 0-6)
        "day_0": "Monday",
        "day_1": "Tuesday",
        "day_2": "Wednesday",
        "day_3": "Thursday",
        "day_4": "Friday",
        "day_5": "Saturday",
        "day_6": "Sunday",
        
        # Day Short Codes (Card Display)
        "day_mon_short": "Mon",
        "day_tue_short": "Tue",
        "day_wed_short": "Wed",
        "day_thu_short": "Thu",
        "day_fri_short": "Fri",
        "day_sat_short": "Sat",
        "day_sun_short": "Sun",
        
        # Table and Status
        "btn_add_schedule": "ADD SCHEDULE",
        "btn_save_changes": "SAVE CHANGES",
        "btn_cancel_edit": "CANCEL EDIT",
        "col_id": "#",
        "col_destination": "Destination (Matrix Output)",
        "col_source": "Source (Matrix Input)",
        "col_frequency": "Frequency / Date",
        "col_time": "Time",
        "col_status": "Status",
        "status_waiting_time": "WAITING FOR TIME",
        "status_executed": "EXECUTED",
        "status_disabled": "DISABLED",
        "btn_remove_selected": "REMOVE SELECTED",
        "btn_edit_selected": "EDIT SELECTED",
        "btn_run_now": "RUN SELECTED NOW",
        "footer_engineering_team": "Created by Gabriel Menge",
        
        # Real-Time Monitoring Tab
        "rt_panel_title": "MATRIX ROUTINE MONITORING PANEL",
        "rt_destination_prefix": "DESTINATION",
        "rt_status_waiting": "WAITING",
        "rt_status_executed": "EXECUTED",
        "rt_no_schedules_msg": "No destinations have scheduled routines at the moment.",

        # Settings Tab
        "settings_net_config_title": "Network Configuration (AJA KUMO Router)",
        "settings_ip_label": "Router IP Address:",
        "settings_btn_save_ip": "SAVE",
        "settings_ip_in_use": "Current IP in Use:",
        "settings_inputs_title": "Input Management (Sources)",
        "settings_inputs_list": "Sources List (1 to 64):",
        "settings_outputs_title": "Output Management (Destinations)",
        "settings_outputs_list": "Destinations List (1 to 64):",
        "settings_filter_placeholder": "Filter:",
        "settings_btn_edit_label": "Edit Label",
        "settings_language_label": "System Language / Idioma:",
        
        # Labels Editing
        "lbl_list_64_pattern": "List (Ports 01 to 64):",
        "btn_edit_label": "Edit Label",
        "title_edit_label": "Edit Label Name",
        "lbl_new_label_name": "New Name for Label:",
        "msg_label_updated_title": "Success",
        "msg_label_updated_text": "Label updated successfully!",

        # Chaves adicionadas na revisão do agendador
        "error": "Error",
        "warning": "Warning",
        "success": "Success",
        "titulo_erro": "Error",
        "label_destination": "Destination",
        "label_source": "Source",
        "label_ip_in_use": "IP in use",
        "type_recurrent": "recurring",
        "log_scheduled_auto": "SCHEDULED",
        "log_forced_manual": "MANUAL",
        "log_previous_state": "Previous state",
        "log_new_state": "New state",
        "log_ip_save_error": "Failed to save IP: {err}",
        "msg_ip_save_failed": "Could not save the IP",
        "msg_matrix_failure": "Matrix Failure",
        "status_done_today": "EXECUTED TODAY",
        "status_server_error": "MATRIX ERROR",
        "status_unknown": "unknown",
        "log_switch_retried": "Switch completed after {n} attempts.",
        "err_switch_not_confirmed": "The Matrix responded, but Destination [{dest:02d}] is still on Source {got} (expected: {src}).",
        "msg_invalid_date": "Invalid date: '{data}'. Use YYYY-MM-DD or DD/MM/YYYY.",
        "msg_no_days_selected": "Select at least one day of the week.",
        "ip_password_label": "Router password (leave blank if none):",
        "settings_password_label": "Password:",
        "settings_conn_testing": "Testing connection...",
        "settings_conn_ok": "● Connected",
        "settings_conn_auth": "● Authentication failed",
        "settings_conn_fail": "● No connection",
        "settings_conn_http": "● Unexpected response (HTTP {status})",
        "log_auth_required": "AUTHENTICATION failure on the Matrix ({ip}): the router requires a password and none is configured. Enter it in Settings.",
        "log_auth_rejected": "AUTHENTICATION failure on the Matrix ({ip}): the configured password was rejected. Check the password in Settings.",
        "log_password_changed": "Matrix password changed.",
        "log_password_removed": "Matrix password removed.",
        "log_password_unreadable": "The saved Matrix password could not be read (config.json from another computer or user?). Enter the password again in Settings.",
        "status_auth_error": "Authentication Error",
        "err_auth_switch_required": "AUTHENTICATION failure switching Destination [{dest:02d}]: the Matrix ({ip}) requires a password and none is configured.",
        "err_auth_switch_rejected": "AUTHENTICATION failure switching Destination [{dest:02d}]: the Matrix ({ip}) rejected the configured password.",
        "msg_auth_alert_title": "Authentication Failure",
        "msg_auth_required_text": "The Matrix at {ip} requires a password and none is configured.\n\nEnter the password in the Settings tab.",
        "msg_auth_rejected_text": "The Matrix at {ip} rejected the configured password.\n\nCheck the password in the Settings tab.",
        "msg_check_title": "Router Check",
        "msg_check_save_anyway": "{problema}\n\nSave anyway?",
        "msg_date_in_past": "{data} at {hora} is already in the past; the event would never run.",
        "msg_conflict_title": "Schedule conflict",
        "msg_conflict_text": "There is already a schedule for destination {dest} at this time and day:\n\n{lista}\n\nSave anyway?",
        "msg_schedule_not_found": "The schedule being edited no longer exists (it may have run or been removed). Nothing was changed.",
        "msg_schedule_save_error": "Failed to process the schedule:",
        "msg_schedules_save_failed": "Could not save the schedules to disk. Changes may be lost when the program closes.",
        "msg_schedules_corrupted_title": "Schedules not loaded",
        "msg_schedules_corrupted_text": "The agendamentos.json file was damaged and could not be read. A copy was kept at:\n{backup}\n\nThe program started with no schedules.",
        "msg_confirm_delete_many": "Are you sure you want to delete the {n} selected schedules?",
        "msg_language_restart": "Language saved. Close and reopen AjaSchedule to apply it.",
        "msg_language_save_failed": "Could not save the language.",
        "msg_already_running": "AjaSchedule is already open on this computer.",
        "status_failed": "FAILED",
    },
    "es_ES": {
        # Selección de IP de Matriz
        "lbl_source_single": "Origen",
        "lbl_destination_single": "Destino",
        "title_edit_selected": "EDITAR SELECCIÓN - {type} [{num:02d}]",
        "msg_select_item_edit_type": "Por favor, seleccione una programación de la lista para editar.",
        "ip_title": "AjaSchedule - Configuración de la Matriz",
        "ip_instruction": "Ingrese la IP (o nombre) de la Matriz:",
        "btn_save_continue": "Guardar y Continuar",
        "ip_warning_empty": "¡La dirección IP no puede estar vacía!",
        "warning_title": "Aviso",

        # Validación y Cambio de IP
        "msg_invalid_ip_title": "IP Inválida",
        "msg_invalid_ip_text": "Dirección no válida. Use una IP o nombre de host, con puerto opcional (ej.: 192.168.0.2 o 192.168.0.2:8080).",
        "msg_ip_updated_success": "¡Dirección IP de la Matriz actualizada con éxito!",
        "msg_success_title": "Éxito",
        "lbl_current_ip": "IP Actual:",
        "log_ip_changed": "IP de la Matriz cambiada de {old} a {new}",

        # Etiquetas Por Defecto de Fábrica (Entradas / Salidas)
        "default_input_label": "Origen {num}",
        "default_output_label": "Destino {num}",

        # Logs del Sistema y Conexión
        "msg_connection_alert_title": "Error de Conexión",
        "msg_connection_alert_text": "Error al conectar con la Matriz en la IP {ip}.",
        "msg_check_cable": "Verifique el cable de red o la dirección configurada.",
        "log_initialized": "Sistema inicializado.",
        "log_conn_failed": "Error al conectar con la Matriz en la IP {ip}.",
        "log_init_app": "Sistema inicializado y listo.",
        "log_init_testing_conn": "Probando conexión con la Matriz en la IP {ip}...",
        "log_init_conn_success": "Conectado con éxito a la Matriz ({ip}).",
        "log_init_conn_status": "Respuesta de la Matriz ({ip}): Estado HTTP {status}.",
        "log_init_conn_timeout": "Falla de CONEXIÓN con la Matriz ({ip}): tiempo de espera agotado. Verifique el cable de red y la dirección.",
        "log_init_conn_failed": "Falla de CONEXIÓN con la Matriz ({ip}): red inaccesible ({err}).",
        "log_save_agendamentos_failed": "Error al guardar programaciones.",
        "log_status_check_failed": "Error al consultar el estado del Destino [{dest}].",
        "log_conn_unreachable": "Matriz en la IP {ip} no está accesible en la red.",
        "log_time_at": "a las",

        # Logs de Acciones
        "status_done_manual": "Ejecutado manualmente",
        "status_connection_error": "Error de Conexión",
        "err_http_switch": "Error HTTP {code} al conmutar Destino [{dest:02d}].",
        "err_connection_switch": "Falla de CONEXIÓN al conmutar: Matriz en la IP {ip} inaccesible.",
        "log_routine_updated": "Rutina actualizada: Destino [{dest_new}] <- Origen [{src_new}] {time_at} {time_new}",
        "log_routine_added": "Rutina creada: Destino [{dest}] <- Origen [{src}] {time_at} {time}",
        "log_routine_deleted": "Rutina eliminada: Destino [{dest}]",
        "log_routine_removed": "Rutina eliminada: Destino [{dest}] <- Origen [{src}]",
        "log_single_event_removed": "Evento eliminado: Destino [{dest}] <- Origen [{src}]",
        "log_routine_executed": "Conmutación ejecutada con éxito: Destino [{dest}] <- Origen [{src}]",

        # Interfaz General
        "lbl_event_date": "Fecha del Evento (DD/MM/AAAA):",
        "msg_select_item_title": "Atención",
        "msg_select_item_edit": "Por favor, seleccione una programación de la lista para editar.",
        "msg_select_item_delete": "Por favor, seleccione una programación de la lista para eliminar.",
        "msg_select_item_run": "Por favor, seleccione una programación de la lista para ejecutar.",
        "msg_confirm_delete_title": "Confirmar Eliminación",
        "msg_confirm_delete_text": "¿Está seguro de que desea eliminar la programación seleccionada?",
        "app_title": "Programador KUMO 64x64",
        "btn_cancel": "CANCELAR",
        "btn_confirm": "CONFIRMAR",
        "btn_save": "GUARDAR",
        
        # Pestañas
        "tab_schedule": "Programar Conmutaciones",
        "tab_monitor": "Monitoreo en Tiempo Real",
        "tab_logs": "Logs del Sistema",
        "tab_config": "Configuración",
        
        # Formulario
        "frame_new_schedule": "NUEVA PROGRAMACIÓN DE RUTINA",
        "lbl_destination": "Destino:",
        "lbl_source": "Origen:",
        "lbl_frequency": "Frecuencia:",
        "lbl_time": "Hora:",
        "btn_now": "AHORA",
        "btn_add_schedule_action": "+ PROGRAMAR",
        "unit_hours": "h",
        "unit_minutes": "min",
        "placeholder_select_destination": "Seleccione Destino...",
        "placeholder_select_source": "Seleccione Origen...",
        
        # Popups
        "title_freq_popup": "Seleccionar Frecuencia / Días",
        "header_freq_routine": "FRECUENCIA DE LA RUTINA",
        "radio_recurring_days": "Días Recurrentes",
        "radio_single_date": "Fecha Única",
        "btn_confirm_freq": "CONFIRMAR FRECUENCIA",
        "title_select_days": "Seleccionar Días",
        "header_select_days": "SELECCIONE LOS DÍAS DE LA SEMANA",
        "lbl_filter": "Filtrar:",
        "btn_confirm_selection": "CONFIRMAR SELECCIÓN",
        "title_select_destination": "Seleccionar Destino",
        "header_select_destination": "SELECCIONE EL DESTINO",
        "title_select_source": "Seleccionar Origem",
        "header_select_source": "SELECCIONE EL ORIGEN",
        "title_select_hour": "Seleccionar Hora",
        "header_select_hour": "SELECCIONE LA HORA",
        "unit_hours_plural": "Horas",
        "title_select_minute": "Seleccionar Minuto",
        "header_select_minute": "SELECCIONE EL MINUTO",
        "unit_minutes_plural": "Minutos",
        
        # Días y Frecuencias
        "freq_everyday": "Todos los Días",
        "freq_every_day": "Todos los Días",
        "freq_once": "Una Sola Vez",
        "day_monday": "Lunes",
        "day_tuesday": "Martes",
        "day_wednesday": "Miércoles",
        "day_thursday": "Jueves",
        "day_friday": "Viernes",
        "day_saturday": "Sábado",
        "day_sunday": "Domingo",

        # Mapeo Numérico de Días (Index 0-6)
        "day_0": "Lunes",
        "day_1": "Martes",
        "day_2": "Miércoles",
        "day_3": "Jueves",
        "day_4": "Viernes",
        "day_5": "Sábado",
        "day_6": "Domingo",
        
        "day_mon_short": "lun",
        "day_tue_short": "mar",
        "day_wed_short": "mié",
        "day_thu_short": "jue",
        "day_fri_short": "vie",
        "day_sat_short": "sáb",
        "day_sun_short": "dom",
        
        # Tabla y Botones
        "btn_add_schedule": "AGREGAR PROGRAMACIÓN",
        "btn_save_changes": "GUARDAR CAMBIOS",
        "btn_cancel_edit": "CANCELAR EDICIÓN",
        "col_id": "#",
        "col_destination": "Destino (Salida Matriz)",
        "col_source": "Origen (Entrada Matriz)",
        "col_frequency": "Frecuencia / Fecha",
        "col_time": "Hora",
        "col_status": "Estado",
        "status_waiting_time": "ESPERANDO HORA",
        "status_executed": "EJECUTADO",
        "status_disabled": "DESACTIVADO",
        "btn_remove_selected": "ELIMINAR SELECCIONADO",
        "btn_edit_selected": "EDITAR SELECCIONADO",
        "btn_run_now": "EJECUTAR AHORA",
        "footer_engineering_team": "Desarrollado por Gabriel Menge",
        
        # Monitoreo
        "rt_panel_title": "PANEL DE MONITOREO DE RUTINAS DE LA MATRIZ",
        "rt_destination_prefix": "DESTINO",
        "rt_status_waiting": "ESPERANDO",
        "rt_status_executed": "EJECUTADO",
        "rt_no_schedules_msg": "Ningún destino tiene rutinas programadas en este momento.",

        # Pestaña Configuración
        "settings_net_config_title": "Configuración de Red (Matriz AJA KUMO)",
        "settings_ip_label": "Dirección IP de la Matriz:",
        "settings_btn_save_ip": "GUARDAR",
        "settings_ip_in_use": "IP Actual en Uso:",
        "settings_inputs_title": "Gestión de Entradas (Orígenes)",
        "settings_inputs_list": "Lista de Orígenes (1 a 64):",
        "settings_outputs_title": "Gestión de Salidas (Destinos)",
        "settings_outputs_list": "Lista de Destinos (1 a 64):",
        "settings_filter_placeholder": "Filtrar:",
        "settings_btn_edit_label": "Editar Etiqueta",
        "settings_language_label": "Idioma del Sistema / Language:",
        
        # Edición de Etiquetas
        "lbl_list_64_pattern": "Lista (Puertos 01 a 64):",
        "btn_edit_label": "Editar Etiqueta",
        "title_edit_label": "Editar Nombre de la Etiqueta",
        "lbl_new_label_name": "Nuevo Nombre para la Etiqueta:",
        "msg_label_updated_title": "Éxito",
        "msg_label_updated_text": "¡Etiqueta actualizada con éxito!",

        # Chaves adicionadas na revisão do agendador
        "error": "Error",
        "warning": "Aviso",
        "success": "Éxito",
        "titulo_erro": "Error",
        "label_destination": "Destino",
        "label_source": "Origen",
        "label_ip_in_use": "IP en uso",
        "type_recurrent": "recurrente",
        "log_scheduled_auto": "PROGRAMADO",
        "log_forced_manual": "MANUAL",
        "log_previous_state": "Estado anterior",
        "log_new_state": "Nuevo estado",
        "log_ip_save_error": "Error al guardar la IP: {err}",
        "msg_ip_save_failed": "No se pudo guardar la IP",
        "msg_matrix_failure": "Falla en la Matriz",
        "status_done_today": "EJECUTADO HOY",
        "status_server_error": "ERROR EN LA MATRIZ",
        "status_unknown": "desconocido",
        "log_switch_retried": "Conmutación completada después de {n} intentos.",
        "err_switch_not_confirmed": "La Matriz respondió, pero el Destino [{dest:02d}] sigue en el Origen {got} (esperado: {src}).",
        "msg_invalid_date": "Fecha inválida: '{data}'. Use AAAA-MM-DD o DD/MM/AAAA.",
        "msg_no_days_selected": "Seleccione al menos un día de la semana.",
        "ip_password_label": "Contraseña de la Matriz (deje en blanco si no hay):",
        "settings_password_label": "Contraseña:",
        "settings_conn_testing": "Probando conexión...",
        "settings_conn_ok": "● Conectado",
        "settings_conn_auth": "● Falla de autenticación",
        "settings_conn_fail": "● Sin conexión",
        "settings_conn_http": "● Respuesta inesperada (HTTP {status})",
        "log_auth_required": "Falla de AUTENTICACIÓN en la Matriz ({ip}): la matriz exige contraseña y no hay ninguna configurada. Ingrésela en Configuración.",
        "log_auth_rejected": "Falla de AUTENTICACIÓN en la Matriz ({ip}): la contraseña configurada fue rechazada. Verifique la contraseña en Configuración.",
        "log_password_changed": "Contraseña de la Matriz cambiada.",
        "log_password_removed": "Contraseña de la Matriz eliminada.",
        "log_password_unreadable": "No se pudo leer la contraseña guardada de la Matriz (¿config.json de otro equipo o usuario?). Ingrésela nuevamente en Configuración.",
        "status_auth_error": "Error de Autenticación",
        "err_auth_switch_required": "Falla de AUTENTICACIÓN al conmutar el Destino [{dest:02d}]: la Matriz ({ip}) exige contraseña y no hay ninguna configurada.",
        "err_auth_switch_rejected": "Falla de AUTENTICACIÓN al conmutar el Destino [{dest:02d}]: la Matriz ({ip}) rechazó la contraseña configurada.",
        "msg_auth_alert_title": "Falla de Autenticación",
        "msg_auth_required_text": "La Matriz en {ip} exige contraseña y no hay ninguna configurada.\n\nIngrese la contraseña en la pestaña Configuración.",
        "msg_auth_rejected_text": "La Matriz en {ip} rechazó la contraseña configurada.\n\nVerifique la contraseña en la pestaña Configuración.",
        "msg_check_title": "Verificación de la Matriz",
        "msg_check_save_anyway": "{problema}\n\n¿Guardar de todos modos?",
        "msg_date_in_past": "La fecha {data} a las {hora} ya pasó; el evento nunca se ejecutaría.",
        "msg_conflict_title": "Conflicto de horario",
        "msg_conflict_text": "Ya existe una programación para el destino {dest} en este horario y día:\n\n{lista}\n\n¿Guardar de todos modos?",
        "msg_schedule_not_found": "La programación en edición ya no existe (puede haberse ejecutado o eliminado). No se cambió nada.",
        "msg_schedule_save_error": "Error al procesar la programación:",
        "msg_schedules_save_failed": "No se pudieron guardar las programaciones en el disco. Los cambios pueden perderse al cerrar el programa.",
        "msg_schedules_corrupted_title": "Programaciones no cargadas",
        "msg_schedules_corrupted_text": "El archivo agendamentos.json estaba dañado y no se pudo leer. Se guardó una copia en:\n{backup}\n\nEl programa se abrió sin programaciones.",
        "msg_confirm_delete_many": "¿Seguro que desea eliminar las {n} programaciones seleccionadas?",
        "msg_language_restart": "Idioma guardado. Cierre y vuelva a abrir AjaSchedule para aplicarlo.",
        "msg_language_save_failed": "No se pudo guardar el idioma.",
        "msg_already_running": "AjaSchedule ya está abierto en este equipo.",
        "status_failed": "FALLÓ",
    }
}

class I18n:
    """Gerenciador central de i18n para suporte a dicionários dinâmicos."""
    _lang = "pt_BR"

    @classmethod
    def set_language(cls, lang_code: str):
        if lang_code in LOCALES:
            cls._lang = lang_code

    @classmethod
    def get_language(cls) -> str:
        return cls._lang

    @classmethod
    def t(cls, key: str, **kwargs) -> str:
        dict_lang = LOCALES.get(cls._lang, LOCALES["pt_BR"])
        text = dict_lang.get(key, LOCALES["pt_BR"].get(key))
        if text is None:
            return key  # chave desconhecida: devolve como está, sem interpretar "{...}"
        if kwargs:
            try:
                return text.format(**kwargs)
            except (KeyError, ValueError, IndexError, AttributeError):
                return text
        return text


# Alias global para facilidade de chamada nos scripts: _("btn_confirm")
_ = I18n.t


_RE_ROTULO_PADRAO = re.compile(r"^(default_input_label|default_output_label):(\d{1,2})$")


def obter_nome_porta(valor_config: str) -> str:
    """
    Recebe o rótulo salvo no labels.json: a chave de um rótulo padrão
    (ex.: 'default_input_label:1', traduzida para o idioma atual) ou um nome
    personalizado, devolvido exatamente como foi digitado (pode conter ':'
    ou '{}', ex.: 'Estúdio A: Câmera 1').
    """
    texto = str(valor_config or "")
    m = _RE_ROTULO_PADRAO.match(texto)
    if m:
        return _(m.group(1), num=m.group(2))
    return texto
