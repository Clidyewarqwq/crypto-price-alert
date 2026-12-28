import urllib.request,json,time
TH={'BTCUSDT':(48000,50000),'ETHUSDT':(1500,1600)}
state={}
while True:
 for s,(lo,hi) in TH.items():
  p=float(json.load(urllib.request.urlopen(f'https://api.binance.com/api/v3/ticker/price?symbol={s}'))['price'])
  cur='low' if p<lo else 'high' if p>hi else 'in'
  if state.get(s) not in (None,cur) and cur!='in': print(s,p,cur)
  state[s]=cur
 time.sleep(300)
