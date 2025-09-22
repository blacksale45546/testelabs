import aiohttp
from telegram import Bot
from telegram.constants import ParseMode
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler
from io import BytesIO
import asyncio
import nest_asyncio
import pandas as pd
import mplfinance as mpf
from datetime import datetime

# ---------------- CONFIGURAÇÕES ----------------
BOT_TOKEN = "8193239481:AAFUykXnOUvDZjSQSqTn7eBo5Bjl8fklFvk"
INTERVAL = 600  # 10 minutos
historico_precos = []  # lista de dicionários: {'time': ..., 'price': ...}
grupos_ativos = {}  # chat_id -> ultima_mensagem_id

# ---------------- FUNÇÕES ----------------
async def pegar_preco_btc():
    url = "https://api.coingecko.com/api/v3/simple/price?ids=bitcoin&vs_currencies=usd"
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as resp:
            data = await resp.json()
            return float(data['bitcoin']['usd'])

def gerar_grafico_candlestick(precos):
    if not precos:
        return None

    df = pd.DataFrame(precos)
    df['time'] = pd.to_datetime(df['time'])
    df.set_index('time', inplace=True)
    df['Open'] = df['price']
    df['High'] = df['price']
    df['Low'] = df['price']
    df['Close'] = df['price']

    fig, ax = mpf.plot(df, type='candle', style='charles', returnfig=True, figsize=(6,3))
    buffer = BytesIO()
    fig.savefig(buffer, format='PNG', transparent=True)
    buffer.seek(0)
    return buffer

def analisar_entrada(precos):
    if len(precos) < 3:
        return "⚪ Neutro"
    
    p = [x['price'] for x in precos[-3:]]
    if p[-1] < p[-2] < p[-3]:
        return "🔵 Possível momento de compra"
    elif p[-1] > p[-2] > p[-3]:
        return "⚪ Aguarde antes de entrar"
    else:
        return "⚪ Neutro"

async def enviar_alerta(context: ContextTypes.DEFAULT_TYPE):
    preco = await pegar_preco_btc()
    historico_precos.append({'time': datetime.now(), 'price': preco})
    if len(historico_precos) > 20:
        historico_precos.pop(0)

    if len(historico_precos) > 1:
        variacao = preco - historico_precos[-2]['price']
        emoji = "🔺" if variacao > 0 else "🔻" if variacao < 0 else "➡️"
        sinal = "+" if variacao > 0 else ""
    else:
        variacao = 0
        emoji = "➡️"
        sinal = ""

    analise = analisar_entrada(historico_precos)

    mensagem = (
        f"🚀 *Smartabot Labs Alerta*\n\n"
        f"💰 Preço do BTC: ${preco:,.2f} {emoji}\n"
        f"📊 Variação: {sinal}{variacao:,.2f} USD\n"
        f"📈 Análise de entrada: {analise}\n"
        f"⏰ Atualizado a cada 10 minutos\n\n"
        f"💻 Developer: @Ceomemebattle"
    )

    grafico = gerar_grafico_candlestick(historico_precos)

    for chat_id in list(grupos_ativos.keys()):
        ultima_id = grupos_ativos.get(chat_id)
        try:
            if ultima_id:
                await context.bot.delete_message(chat_id=chat_id, message_id=ultima_id)
        except:
            pass

        try:
            msg = await context.bot.send_photo(
                chat_id=chat_id,
                photo=grafico,
                caption=mensagem,
                parse_mode=ParseMode.MARKDOWN
            )
            grupos_ativos[chat_id] = msg.message_id
        except Exception as e:
            print(f"Erro ao enviar alerta para {chat_id}: {e}")

async def iniciar_alertas(update, context):
    chat_id = update.effective_chat.id
    grupos_ativos[chat_id] = None
    await update.message.reply_text(
        "✅ Alertas do BTC iniciados! Você receberá atualizações a cada 10 minutos."
    )
    job_names = [job.name for job in context.job_queue.jobs()]
    if "btc_alerta" not in job_names:
        context.job_queue.run_repeating(enviar_alerta, interval=INTERVAL, first=0, name="btc_alerta")

async def preco_hoje(update, context):
    preco = await pegar_preco_btc()
    mensagem = f"💹 Preço atual do BTC: ${preco:,.2f}\n💻 Developer: @Ceomemebattle"
    await update.message.reply_text(mensagem)

# ---------------- INICIALIZAÇÃO ----------------
async def main():
    app = ApplicationBuilder().token(BOT_TOKEN).pool_timeout(30).build()
    app.add_handler(CommandHandler("start", iniciar_alertas))
    app.add_handler(CommandHandler("preco", preco_hoje))
    print("🤖 Smartabot Labs Alerta rodando...")
    await app.run_polling()

if __name__ == "__main__":
    nest_asyncio.apply()
    asyncio.run(main())
