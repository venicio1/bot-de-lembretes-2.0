from flask import Flask, request
from twilio.twiml.messaging_response import MessagingResponse
from dateparser.search import search_dates
import re
from datetime import datetime

app = Flask(__name__)

# --- BANCO DE DADOS TEMPORÁRIO (MEMÓRIA) ---
# Atenção: No plano grátis do Render, se o servidor reiniciar, essa lista zera.
# Para um app real, depois conectamos um banco de dados de verdade (SQLite/Postgres).
agenda = []

# --- O CÉREBRO (Lógica de limpeza de texto) ---
def formatar_horas_para_robo(texto):
    texto_ajustado = texto.lower()
    
    # 1. Tira a palavra "dia" (vilão)
    texto_ajustado = re.sub(r'\bdia\b', '', texto_ajustado) 
    
    # 2. Traduz palavras para números
    mapa_numeros = {
        "uma": "1", "duas": "2", "tres": "3", "três": "3",
        "quatro": "4", "cinco": "5", "seis": "6", "sete": "7",
        "oito": "8", "nove": "9", "dez": "10", "onze": "11", "doze": "12",
        "meio dia": "12:00", "meia noite": "00:00"
    }
    for palavra, numero in mapa_numeros.items():
        texto_ajustado = re.sub(fr'\b{palavra}\b', numero, texto_ajustado)

    # 3. Converte "da tarde/noite" (+12h) e "da manhã"
    def converter_tarde(match):
        hora = int(match.group(1))
        if hora < 12: hora += 12
        return f" às {hora}:00" 

    texto_ajustado = re.sub(r'(\d+)\s*da\s*(tarde|noite)', converter_tarde, texto_ajustado)
    texto_ajustado = re.sub(r'(\d+)\s*da\s*(manhã|manha)', r' às \1:00', texto_ajustado)
    texto_ajustado = re.sub(r'(?<!às )(?<!as )\b(\d{1,2})\s*h(oras)?', r' às \1:00', texto_ajustado, flags=re.IGNORECASE)
    
    return texto_ajustado

# --- ROTA PRINCIPAL (Onde o WhatsApp bate) ---
@app.route("/bot", methods=['POST'])
def bot():
    # 1. Recebe a mensagem do WhatsApp (via Twilio)
    msg_recebida = request.values.get('Body', '').lower()
    resp = MessagingResponse()
    msg_resposta = resp.message()

    # 2. Verifica se é comando de consulta
    if "agenda" in msg_recebida or "o que tenho" in msg_recebida:
        if not agenda:
            msg_resposta.body("📅 Sua agenda está vazia.")
        else:
            texto_agenda = "📅 **Seus Compromissos:**\n"
            for item in agenda:
                texto_agenda += f"👉 {item['data']} às {item['hora']} - {item['tarefa']}\n"
            msg_resposta.body(texto_agenda)
        return str(resp)

    # 3. Tenta Agendar (Usa o Cérebro)
    msg_processada = formatar_horas_para_robo(msg_recebida)
    config = {'PREFER_DATES_FROM': 'future', 'DATE_ORDER': 'DMY', 'TIMEZONE': 'America/Sao_Paulo'}
    
    try:
        resultado = search_dates(msg_processada, languages=['pt'], settings=config)
        
        if resultado:
            texto_achado, data_obj = resultado[-1]
            data_fmt = data_obj.strftime("%d/%m/%Y")
            hora_fmt = data_obj.strftime("%H:%M")
            
            # Limpa a tarefa
            tarefa = msg_processada.replace(texto_achado, "").replace("às", "").strip()
            if not tarefa: tarefa = "Compromisso sem nome"

            # Salva na memória
            agenda.append({'data': data_fmt, 'hora': hora_fmt, 'tarefa': tarefa})
            
            msg_resposta.body(f"✅ **Agendado!**\n🗓 {data_fmt} às {hora_fmt}\n📝 {tarefa}")
        else:
            msg_resposta.body("❌ Não entendi a data/hora. Tente: 'Reunião amanhã às 15h'.")
            
    except Exception as e:
        msg_resposta.body(f"⚠️ Ocorreu um erro interno: {str(e)}")

    return str(resp)

# Inicia o servidor
if __name__ == "__main__":
    app.run(host='0.0.0.0', port=5000)
