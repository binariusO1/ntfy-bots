from flask import Flask
import threading
import time
import stock_agent

app = Flask(__name__)

def agent_thread():
    while True:
        stock_agent.run_agent()
        time.sleep(stock_agent.CHECK_INTERVAL)

threading.Thread(target=agent_thread, daemon=True).start()

@app.route("/")
def index():
    return "Agent giełdowy działa 🚀"

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=3000)