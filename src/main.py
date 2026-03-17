import logging
import os
import signal
import sys
from flask import Flask
from dotenv import load_dotenv

from mediator import OpenHIMMediator
from mediators.hl7v2_medplum import create_hl7v2_medplum_blueprint

load_dotenv()

# So mediator request/RIS logs show in docker logs
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    stream=sys.stdout,
)

app = Flask(__name__)
mediator = OpenHIMMediator()

# Register integration blueprints
app.register_blueprint(create_hl7v2_medplum_blueprint(mediator))


def signal_handler(sig, frame):
    """Handle shutdown gracefully"""
    print("Shutting down...")
    mediator.stop_heartbeat()
    sys.exit(0)


signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)


if __name__ == "__main__":
    mediator.register_mediator()
    app.run(host="0.0.0.0", port=3000)
