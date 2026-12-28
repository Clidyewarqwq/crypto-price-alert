"""Threshold alert with crossing-only logic."""
import argparse,json,logging,time,urllib.request
logging.basicConfig(level=logging.INFO,format="%(asctime)s %(message)s")
def price(sym):
 with urllib.request.urlopen(f"https://data-api.binance.vision/api/v3/ticker/price?symbol={sym}",timeout=10) as r:
  return float(json.load(r)["price"])
def zone(p,lo,hi): return "low" if p<lo else "high" if p>hi else "in"
def main():
 ap=argparse.ArgumentParser(); ap.add_argument("--config",default="config.json"); a=ap.parse_args()
 cfg=json.load(open(a.config)); state={}
 while True:
  for sym,(lo,hi) in cfg["thresholds"].items():
   try: p=price(sym)
   except Exception as e: logging.warning("%s %s",sym,e); continue
   z=zone(p,lo,hi)
   if state.get(sym) not in (None,z) and z!="in": logging.info("ALERT %s %.2f %s",sym,p,z)
   state[sym]=z
  time.sleep(cfg.get("interval",300))
if __name__=="__main__": main()
