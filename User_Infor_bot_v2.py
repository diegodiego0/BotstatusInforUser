import json
import os
import requests
from datetime import datetime
from telethon.sync import TelegramClient, events
from telethon.errors import FloodWaitError
import time

# --- CONFIGURAÇÕES DO USUÁRIO (API) ---
API_ID = "00000"
API_HASH = "xxxxxx"
PHONE = "+5511123456789"

# --- CONFIGURAÇÕES DO BOT DE NOTIFICAÇÃO ---
BOT_TOKEN = "xxxxxxxxxx"
MEU_CHAT_ID = "12345678"

# --- CAMINHOS ---
FOLDER_PATH = "/sdcard/TelegramUserInfo"
FILE_PATH = os.path.join(FOLDER_PATH, "database.json")

# --- CRIAR PASTAS NECESSÁRIAS ---
os.makedirs(os.path.dirname(FILE_PATH), exist_ok=True)

# --- CRIAR ARQUIVO SE NÃO EXISTIR ---
if not os.path.exists(FILE_PATH):
    with open(FILE_PATH, 'w', encoding='utf-8') as f:
        json.dump({}, f)

# --- LIMPAR SESSÃO ANTERIOR ---
SESSION_NAME = 'sessao_monitor'
if os.path.exists(f"{SESSION_NAME}.session"):
    os.remove(f"{SESSION_NAME}.session")
if os.path.exists(f"{SESSION_NAME}.session-journal"):
    os.remove(f"{SESSION_NAME}.session-journal")

# CLIENTE USUÁRIO (para monitorar grupos)
client = TelegramClient(SESSION_NAME, API_ID, API_HASH)

# CLIENTE BOT (para responder comandos)
bot = TelegramClient('bot_busca', API_ID, API_HASH)

def notificar_bot(mensagem):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {"chat_id": MEU_CHAT_ID, "text": mensagem, "parse_mode": "Markdown"}
    try:
        requests.post(url, data=payload)
    except Exception as e:
        print(f"Erro ao enviar notificação: {e}")

def carregar_dados():
    if os.path.exists(FILE_PATH):
        with open(FILE_PATH, 'r', encoding='utf-8') as f:
            try:
                return json.load(f)
            except:
                return {}
    return {}

def buscar_usuario(query):
    db = carregar_dados()

    # busca por ID
    if query.isdigit():
        return db.get(query)

    # busca por username
    for uid, dados in db.items():
        if dados["username_atual"].lower() == query.lower():
            return dados

    return None

# --- COMANDO DO BOT ---
@bot.on(events.NewMessage(pattern=r'/buscar (.+)'))
async def comando_buscar(event):
    consulta = event.pattern_match.group(1).strip()
    resultado = buscar_usuario(consulta)

    if not resultado:
        await event.reply("❌ Usuário não encontrado.")
        return

    historico = "\n".join(
        f"{h['data']} → {h['tipo']} ({h['de']} ➜ {h['para']})"
        for h in resultado["historico"][-5:]
    ) or "Sem histórico"

    resposta = (
        f"👤 ID: {resultado['id']}\n"
        f"📛 Nome: {resultado['nome_atual']}\n"
        f"🆔 Username: {resultado['username_atual']}\n\n"
        f"📜 Últimas mudanças:\n{historico}"
    )

    await event.reply(resposta)

async def monitorar():
    await client.start(PHONE)
    db = carregar_dados()
    agora = datetime.now().strftime("%d/%m/%Y %H:%M:%S")

    async for dialog in client.iter_dialogs():
        if dialog.is_group or dialog.is_channel:
            nome_grupo = dialog.name
            print(f"Varrendo: {nome_grupo}")

            try:
                async for user in client.iter_participants(dialog.id):
                    if user.bot:
                        continue

                    uid = str(user.id)
                    nome_atual = f"{user.first_name or ''} {user.last_name or ''}".strip()
                    user_atual = f"@{user.username}" if user.username else "Nenhum"

                    if uid not in db:
                        db[uid] = {
                            "id": user.id,
                            "nome_atual": nome_atual,
                            "username_atual": user_atual,
                            "historico": []
                        }
                    else:
                        if db[uid]["nome_atual"] != nome_atual:
                            msg = (f"🔔 *ALTERAÇÃO DE NOME*\n"
                                   f"👤 Usuário: {uid}\n"
                                   f"❌ Antigo: {db[uid]['nome_atual']}\n"
                                   f"✅ Novo: {nome_atual}\n"
                                   f"📍 Grupo: {nome_grupo}")
                            notificar_bot(msg)
                            db[uid]["historico"].append({
                                "data": agora,
                                "tipo": "NOME",
                                "de": db[uid]["nome_atual"],
                                "para": nome_atual
                            })
                            db[uid]["nome_atual"] = nome_atual

                        if db[uid]["username_atual"] != user_atual:
                            msg = (f"🆔 *MUDANÇA DE USERNAME*\n"
                                   f"👤 Nome: {nome_atual}\n"
                                   f"❌ Antigo: {db[uid]['username_atual']}\n"
                                   f"✅ Novo: {user_atual}\n"
                                   f"📍 Grupo: {nome_grupo}")
                            notificar_bot(msg)
                            db[uid]["historico"].append({
                                "data": agora,
                                "tipo": "USER",
                                "de": db[uid]["username_atual"],
                                "para": user_atual
                            })
                            db[uid]["username_atual"] = user_atual

            except FloodWaitError as e:
                time.sleep(e.seconds)
            except:
                continue

    with open(FILE_PATH, 'w', encoding='utf-8') as f:
        json.dump(db, f, indent=4, ensure_ascii=False)

async def main():
    await bot.start(bot_token=BOT_TOKEN)
    await monitorar()
    print("Bot ativo. Use /buscar ID ou /buscar @username")
    await bot.run_until_disconnected()

with client:
    client.loop.run_until_complete(main())