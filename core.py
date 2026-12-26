import time
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape
import requests

URL = "https://d1zpa9eaxy19y4.cloudfront.net/core"
NS = "http://starrhealth.example/core/v1"
token = None

def post(op, fields):
    body = "".join(f"<{k}>{escape(str(v))}</{k}>" for k, v in fields.items())
    xml = ('<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">'
           f'<soap:Body><{op} xmlns="{NS}">{body}</{op}></soap:Body></soap:Envelope>')
    r = requests.post(URL, data=xml.encode(), timeout=30,
        headers={"Content-Type": "text/xml; charset=utf-8", "SOAPAction": op})
    values = {e.tag.split("}")[-1]: e.text for e in ET.fromstring(r.content).iter()}
    return r.text, values

def call(op, **fields):
    global token
    for attempt in range(5):
        try:
            if not token:
                text, v = post("Login", {"Username": "sandbox", "Password": "starr-sandbox"})
                token = v.get("SessionToken")
                if not token:
                    time.sleep(2 ** attempt)
                    continue
            text, v = post(op, {"SessionToken": token, **fields})
        except (requests.RequestException, ET.ParseError):
            time.sleep(2 ** attempt)
            continue
        if "SESSION_EXPIRED" in text:
            token = None
        elif "SYSTEM_BUSY" in text:
            time.sleep(2 ** attempt)
        elif "Fault>" in text:
            raise RuntimeError(text)
        else:
            return v
    raise RuntimeError(f"{op} failed after 5 attempts")