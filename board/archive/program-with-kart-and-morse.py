# Live Link + Morse + Disco + Snake on the board's screen with sound.
import esp32, machine, time, struct, framebuf
from machine import Pin, SPI, I2C, I2S, PWM
btn = machine.Pin(0, machine.Pin.IN, machine.Pin.PULL_UP)
presses, was, n = 0, 1, 0
last = time.ticks_ms()
pend = None
act = ''
held = False
hwmsg = ''
MORSE = {'A':'.-','B':'-...','C':'-.-.','D':'-..','E':'.','F':'..-.','G':'--.','H':'....','I':'..','J':'.---','K':'-.-','L':'.-..','M':'--','N':'-.','O':'---','P':'.--.','Q':'--.-','R':'.-.','S':'...','T':'-','U':'..-','V':'...-','W':'.--','X':'-..-','Y':'-.--','Z':'--..','0':'-----','1':'.----','2':'..---','3':'...--','4':'....-','5':'.....','6':'-....','7':'--...','8':'---..','9':'----.','.':'.-.-.-',',':'--..--','?':'..--..','!':'-.-.--','-':'-....-','/':'-..-.','@':'.--.-.'}
DISCO = [(60,0,0),(0,60,0),(0,0,60),(60,60,0),(0,60,60),(60,0,60),(60,25,0)]
# Screen (ST7789 240x320): DC 39, CS 47, CLK 41, SDA 40, BLK 42. Joystick: X 4, Y 5, SW 6.
# Audio codec: SDA 1, SCL 2, PA_EN 48, DIN 12, WS 13, BCLK 14, MCLK 38.
JX, JY, JSW = 4, 5, 6
VQ = {'d': '', 'n': 0, 't': 0, 'on': False, 'js': 1, 'hold': '', 'ht': 0}


def adc0(p):
 if not SET['js']:
  return 2048
 return mos.adc(p)


def vstep():
 if VQ['n'] <= 0 and not VQ['on']:
  return
 now = time.ticks_ms()
 if time.ticks_diff(now, VQ['t']) < 0:
  return
 if VQ['on']:
  VQ['on'] = False
  VQ['n'] -= 1
  VQ['t'] = time.ticks_add(now, 120)
 else:
  VQ['on'] = True
  VQ['t'] = time.ticks_add(now, 220 if VQ['d'] == 'p' else 130)


def adc(p):
 vstep()
 v = adc0(p)
 dd = ''
 if VQ['on']:
  dd = VQ['d']
 elif VQ['hold'] and time.ticks_diff(time.ticks_ms(), VQ['ht']) < 0:
  dd = VQ['hold']
 if dd and dd in 'udlr':
  x = {'l': -2000, 'r': 2000}.get(dd, 0)
  y = {'u': -2000, 'd': 2000}.get(dd, 0)
  if act != 'menu':
   if SET['fx']:
    x = -x
   if SET['fy']:
    y = -y
   if SET['sw']:
    x, y = y, x
  v += x if p == JX else (y if p == JY else 0)
 return v


class VPin:
 def __init__(self):
  self.p = Pin(JSW, Pin.IN, Pin.PULL_UP)

 def value(self):
  vstep()
  if VQ['on'] and VQ['d'] == 'p':
   return 0
  return self.p.value() if SET['js'] else 1
CELL, GW, GH, GY = 16, 15, 18, 32
RATE = 16000
def rgb(r, g, b):
 return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
BG = rgb(15, 26, 11)
BODY = rgb(124, 194, 67)
HEAD = rgb(200, 245, 138)
FOOD = rgb(232, 89, 12)
FG = rgb(155, 225, 93)
BLACK = 0
ROAD = rgb(96, 96, 106)
TEAL = rgb(24, 150, 160)
KY = rgb(240, 200, 40)
KB = rgb(30, 30, 36)
LINE = rgb(235, 235, 235)
DARK = rgb(20, 24, 40)
BLUE = rgb(40, 90, 220)
ORANGE = rgb(230, 150, 30)
CROWD = [rgb(200, 60, 40), rgb(40, 60, 160), rgb(220, 160, 50), rgb(120, 40, 100), rgb(50, 130, 80)]
class Tft:
 def __init__(self):
  self.spi = SPI(1, baudrate=40000000, polarity=0, phase=0, sck=Pin(41), mosi=Pin(40))
  self.dc = Pin(39, Pin.OUT, value=0)
  self.cs = Pin(47, Pin.OUT, value=1)
  self.bl = Pin(42, Pin.OUT, value=0)
  self.cmd(0x01)
  time.sleep_ms(150)
  self.cmd(0x11)
  time.sleep_ms(120)
  self.cmd(0x3A, b'\x55')
  self.cmd(0x36, b'\x00')
  self.cmd(0x21)
  self.cmd(0x13)
  time.sleep_ms(10)
  self.cmd(0x29)
  time.sleep_ms(50)
 def cmd(self, c, d=None):
  self.cs(0)
  self.dc(0)
  self.spi.write(bytes([c]))
  if d:
   self.dc(1)
   self.spi.write(d)
  self.cs(1)
 def blit(self, x, y, w, h, buf):
  self.cmd(0x2A, struct.pack('>HH', x, x + w - 1))
  self.cmd(0x2B, struct.pack('>HH', y, y + h - 1))
  self.cmd(0x2C)
  self.cs(0)
  self.dc(1)
  self.spi.write(buf)
  self.cs(1)
 def rect(self, x, y, w, h, col):
  x = max(0, min(240 - w, int(x)))
  y = max(0, min(320 - h, int(y)))
  self.blit(x, y, w, h, struct.pack('>H', col) * (w * h))
 def fill(self, x, y, w, h, col):
  row = struct.pack('>H', col) * w
  for i in range(h):
   self.blit(x, y + i, w, 1, row)
 def clear(self, col):
  self.cmd(0x2A, struct.pack('>HH', 0, 239))
  self.cmd(0x2B, struct.pack('>HH', 0, 319))
  self.cmd(0x2C)
  self.cs(0)
  self.dc(1)
  chunk = struct.pack('>H', col) * (240 * 20)
  for i in range(16):
   self.spi.write(chunk)
  self.cs(1)
 def text(self, t, x, y, fg, bg, sc=2):
  w = 8 * len(t)
  fb = framebuf.FrameBuffer(bytearray(w), w, 8, framebuf.MONO_HLSB)
  fb.fill(0)
  fb.text(t, 0, 0, 1)
  a = struct.pack('>H', fg) * sc
  b = struct.pack('>H', bg) * sc
  out = bytearray()
  for yy in range(8):
   row = bytearray()
   for xx in range(w):
    row += a if fb.pixel(xx, yy) else b
   out += bytes(row) * sc
  self.blit(x, y, w * sc, 8 * sc, out)
 def close(self):
  try:
   self.clear(BLACK)
   self.bl(0)
   self.spi.deinit()
  except Exception:
   pass
def cell_buf(col):
 p = struct.pack('>H', col)
 b = struct.pack('>H', BG)
 full = b * CELL
 mid = b + p * (CELL - 2) + b
 return full + mid * (CELL - 2) + full
def tone(f, ms, amp=16000):
 per = RATE // f
 half = per // 2
 v = [amp] * half + [-amp] * (per - half)
 one = struct.pack('<%dh' % (2 * per), *[x for a in v for x in (a, a)])
 return one * max(1, (RATE * ms // 1000) // per)
def gap(ms):
 return bytes(RATE * ms // 1000 * 4)
class Sound:
 def __init__(self):
  self.i2s = None
  self.pwm = None
  self.pa = None
  self.on = True
  self.i2c = None
  self.info = ''
  self.i2c = I2C(0, scl=Pin(2), sda=Pin(1), freq=100000)
  addrs = self.i2c.scan()
  self.info = 'i2c:' + ','.join(hex(a) for a in addrs)
  if 0x18 not in addrs and 0x19 not in addrs:
   raise Exception('no codec ' + self.info)
  self.addr = 0x18 if 0x18 in addrs else 0x19
  self.pa = Pin(48, Pin.OUT, value=0)
  try:
   self.i2s = I2S(0, sck=Pin(14), ws=Pin(13), sd=Pin(12), mck=Pin(38), mode=I2S.TX, bits=16, format=I2S.STEREO, rate=RATE, ibuf=32000)
   self.info += ' mck'
  except Exception as e:
   self.info += ' pwm(' + str(e)[:40] + ')'
   self.pwm = PWM(Pin(38), freq=RATE * 256, duty_u16=32768)
   self.info += ' f=%d' % self.pwm.freq()
   self.i2s = I2S(0, sck=Pin(14), ws=Pin(13), sd=Pin(12), mode=I2S.TX, bits=16, format=I2S.STEREO, rate=RATE, ibuf=32000)
  time.sleep_ms(20)
  w = self.w
  w(0x00, 0x1F)
  time.sleep_ms(20)
  w(0x00, 0x00)
  w(0x00, 0x80)
  for r, v in ((0x44, 0x08), (0x01, 0x30), (0x02, 0x00), (0x03, 0x10), (0x16, 0x24), (0x04, 0x10), (0x05, 0x00), (0x0B, 0x00), (0x0C, 0x00), (0x10, 0x1F), (0x11, 0x7F)):
   w(r, v)
  w(0x00, 0x80)
  for r, v in ((0x01, 0x3F), (0x02, 0x00), (0x05, 0x00), (0x03, 0x10), (0x04, 0x10), (0x07, 0x00), (0x08, 0xFF), (0x06, 0x03), (0x09, 0x0C), (0x0A, 0x0C)):
   w(r, v)
  for r, v in ((0x0D, 0x01), (0x0E, 0x02), (0x12, 0x00), (0x13, 0x10), (0x1C, 0x6A), (0x37, 0x08), (0x31, 0x00), (0x32, 0xE0)):
   w(r, v)
  try:
   ids = self.i2c.readfrom_mem(self.addr, 0xFD, 2)
   self.info += ' id%02x%02x' % (ids[0], ids[1])
   self.info += ' r31=%02x' % self.i2c.readfrom_mem(self.addr, 0x31, 1)[0]
  except Exception:
   self.info += ' idfail'
  self.pa(1)
  self.info += ' codec:ok'
 def w(self, r, v):
  self.i2c.writeto_mem(self.addr, r, bytes([v]))
 def play(self, snd):
  if self.on and self.i2s:
   try:
    self.i2s.write(snd)
   except Exception:
    pass
 def close(self):
  for f in (lambda: self.pa(0), lambda: self.i2s.deinit(), lambda: self.pwm.deinit()):
   try:
    f()
   except Exception:
    pass
def post_reading(extra=None):
 global n, last
 n += 1
 if extra:
  mos.post(n=n, presses=presses, temp=esp32.mcu_temperature(), rssi=mos.wlan.status('rssi'), act=act, hw=hwmsg, fx=SET['fx'], fy=SET['fy'], sw=SET['sw'], sd=SET['sd'], js=SET['js'], **extra)
 else:
  mos.post(n=n, presses=presses, temp=esp32.mcu_temperature(), rssi=mos.wlan.status('rssi'), act=act, hw=hwmsg, fx=SET['fx'], fy=SET['fy'], sw=SET['sw'], sd=SET['sd'], js=SET['js'])
 last = time.ticks_ms()
swpin = VPin()
hold0 = 0
SET = {'fx': 0, 'fy': 0, 'sw': 0, 'sd': 1, 'js': 1}
try:
 import json
 SET.update(json.load(open('set.json')))
except Exception:
 pass
def save_set():
 try:
  import json
  json.dump(SET, open('set.json', 'w'))
 except Exception:
  pass
gb = None
base = (0, 0, 0)
def glow(rgb):
 global base, gb
 base = rgb
 gb = None
 try:
  mos.led.hold('on', rgb)
 except Exception:
  pass
def flash(rgb, ms=180):
 global gb
 try:
  mos.led.hold('on', rgb)
 except Exception:
  pass
 gb = time.ticks_add(time.ticks_ms(), ms)
SP = None
BREQ = 0
PRT = ''
UT = None


def setpr(c):
 global SP, PRT, UT, BREQ
 import math, binascii, array
 if 'hd' in c:
  VQ['hold'] = c['hd']
  VQ['ht'] = time.ticks_add(time.ticks_ms(), 3000)
 if 'in' in c:
  d_ = c['in']
  if d_ == 'b' and act == 'globe':
   BREQ = 1
  else:
   VQ['d'] = 'p' if d_ == 'b' else d_
   VQ['n'] = max(1, min(8, int(c.get('n', 1))))
   VQ['on'] = False
   VQ['t'] = 0
 if 'ut' in c:
  UT = (int(c['ut']), time.ticks_ms(), int(c.get('sy', 11)), int(c.get('ld', 0)))
 if 'pr' not in c:
  return
 d = binascii.a2b_base64(c['pr'])
 sp = array.array('f')
 for i in range(96 * 48):
  v = d[i >> 2] >> ((i & 3) * 2) & 3
  if v:
   lo = ((i % 96) + 0.5) / 96 * 6.2832 - 3.1416
   la = 1.5708 - ((i // 96) + 0.5) / 48 * 3.1416
   sp.extend((math.cos(la) * math.sin(lo), math.sin(la), math.cos(la) * math.cos(lo), v))
 SP = sp
 PRT = str(c.get('prt', ''))


def pause(s):
 global pend, hold0, gb
 if gb is not None and time.ticks_diff(time.ticks_ms(), gb) >= 0:
  gb = None
  try:
   mos.led.hold('on', base)
  except Exception:
   pass
 if swpin.value() == 0:
  if not hold0:
   hold0 = time.ticks_ms() or 1
  elif time.ticks_diff(time.ticks_ms(), hold0) > 800 and act in ('snake', 'pong', 'racer', 'invaders', 'breakout', 'tetris', 'asteroids', 'globe'):
   hold0 = 0
   pend = {'menu': 1}
   return True
 else:
  hold0 = 0
 if s >= 0.5 and time.ticks_diff(time.ticks_ms(), last) > 20000:
  t0 = time.ticks_ms()
  post_reading()
  s -= time.ticks_diff(time.ticks_ms(), t0) / 1000
 if s > 0:
  mos.sleep(s)
 c = mos.command()
 if c and ('pr' in c or 'ut' in c or 'in' in c or 'hd' in c):
  try:
   setpr(c)
  except Exception:
   pass
  if 'cfg' not in c and len(c) <= 7:
   return False
 if c:
  ch = False
  for k in SET:
   if k in c and SET[k] != (1 if c[k] else 0):
    SET[k] = 1 if c[k] else 0
    ch = True
  if ch:
   save_set()
  pend = c
  return True
 return False
def other_game(c, me):
 for g in ('snake', 'pong', 'racer', 'invaders', 'breakout', 'tetris', 'asteroids', 'globe', 'globe', 'menu'):
  if g != me and c.get(g):
   return True
 return False
def swap16(c):
 return ((c & 0xFF) << 8) | (c >> 8)
def make_car(body, roof):
 w, h = 22, 36
 buf = bytearray(w * h * 2)
 fb = framebuf.FrameBuffer(buf, w, h, framebuf.RGB565)
 S = swap16
 fb.fill(S(ROAD))
 fb.fill_rect(0, 3, 4, 9, S(KB))
 fb.fill_rect(18, 3, 4, 9, S(KB))
 fb.fill_rect(0, 24, 4, 10, S(KB))
 fb.fill_rect(18, 24, 4, 10, S(KB))
 fb.fill_rect(4, 0, 14, 4, S(body))
 fb.fill_rect(7, 3, 8, 30, S(body))
 fb.fill_rect(4, 10, 14, 18, S(body))
 fb.fill_rect(9, 5, 4, 26, S(roof))
 fb.fill_rect(6, 11, 10, 5, S(DARK))
 fb.fill_rect(8, 17, 6, 6, S(roof))
 fb.fill_rect(6, 24, 10, 3, S(DARK))
 fb.fill_rect(1, 30, 20, 4, S(body))
 fb.fill_rect(1, 34, 20, 2, S(DARK))
 fb.fill_rect(4, 0, 3, 2, S(KY))
 fb.fill_rect(15, 0, 3, 2, S(KY))
 return buf
def make_banana():
 buf = bytearray(12 * 12 * 2)
 fb = framebuf.FrameBuffer(buf, 12, 12, framebuf.RGB565)
 fb.fill(swap16(ROAD))
 fb.fill_rect(1, 4, 10, 5, swap16(KY))
 fb.fill_rect(3, 2, 6, 2, swap16(KY))
 fb.fill_rect(3, 9, 6, 2, swap16(KY))
 fb.fill_rect(0, 5, 2, 3, swap16(KB))
 return buf
def strip(w, period, rows, fn):
 out = bytearray(w * 2 * (rows + period))
 for r in range(rows + period):
  out[r * w * 2:(r + 1) * w * 2] = struct.pack('>H', fn(r % period)) * w
 return memoryview(out)
def rnd(k):
 try:
  import random
  return random.getrandbits(16) % k
 except Exception:
  return time.ticks_us() % k
def snake(c0):
 global act, pend, hwmsg
 cfg = {'fx': 0, 'fy': 0, 'sw': 0, 'sd': 1}
 tft = None
 snd = None
 try:
  act = 'snake'
  glow((0, 40, 0))
  hwmsg = 'starting'
  post_reading({'st': 'starting', 'sc': 0, 'hi': 0})
  tft = Tft()
  tft.clear(BG)
  tft.bl(1)
  hwmsg = 'tft:ok'
  try:
   snd = Sound()
   hwmsg += ' ' + snd.info
  except Exception as e:
   hwmsg += ' sound:' + str(e)[:40]
   if snd:
    snd.close()
   snd = None
  sw = VPin()
  cx = sum(adc0(JX) for _ in range(8)) // 8
  cy = sum(adc0(JY) for _ in range(8)) // 8
  bgc, bodyc, headc, foodc = cell_buf(BG), cell_buf(BODY), cell_buf(HEAD), cell_buf(FOOD)
  s_eat = tone(880, 60) + tone(1318, 90)
  s_start = tone(523, 90) + gap(10) + tone(659, 90) + gap(10) + tone(784, 160)
  s_over = tone(392, 150) + tone(330, 150) + tone(262, 150) + tone(196, 320)
  s_turn = tone(1760, 12, 7000)
  def cell(x, y, buf):
   tft.blit(x * CELL, GY + y * CELL, CELL, CELL, buf)
  def header(score, best):
   tft.text('SCORE%3d' % score, 4, 8, FG, BLACK, 2)
   tft.text('HI%3d' % best, 156, 8, FG, BLACK, 2)
  def sound(s):
   if snd and cfg['sd']:
    snd.play(s)
  def apply(c):
   for k in ('fx', 'fy', 'sw', 'sd'):
    if k in c:
     cfg[k] = 1 if c[k] else 0
  def stick():
   x = adc(JX) - cx
   y = adc(JY) - cy
   if cfg['sw']:
    x, y = y, x
   if cfg['fx']:
    x = -x
   if cfg['fy']:
    y = -y
   if abs(x) < 900 and abs(y) < 900:
    return None
   if abs(x) > abs(y):
    return (1 if x > 0 else -1, 0)
   return (0, 1 if y > 0 else -1)
  apply(c0)
  best = 0
  score = 0
  body = []
  occ = set()
  food = (0, 0)
  d = (1, 0)
  queue = []
  state = 'ready'
  lastd = None
  lastsw = 1
  nxt = 0
  def new_game():
   nonlocal body, occ, food, d, queue, score
   body = [(7, 9), (6, 9), (5, 9)]
   occ = set(body)
   d = (1, 0)
   queue = []
   score = 0
   place()
  def place():
   nonlocal food
   while True:
    f = (rnd(GW), rnd(GH))
    if f not in occ:
     food = f
     return
  def redraw():
   tft.fill(0, GY, 240, GH * CELL, BG)
   for i, (x, y) in enumerate(body):
    cell(x, y, headc if i == 0 else bodyc)
   cell(food[0], food[1], foodc)
   header(score, best)
  def overlay(a, b, sc_a=3):
   tft.text(a, (240 - 8 * len(a) * sc_a) // 2, 120, FG, BG, sc_a)
   tft.text(b, (240 - 8 * len(b) * 2) // 2, 190, FG, BG, 2)
  new_game()
  tft.fill(0, 0, 240, GY, BLACK)
  header(0, 0)
  overlay('SNAKE', 'PRESS STICK', 4)
  post_reading({'st': 'ready', 'sc': 0, 'hi': 0})
  while True:
   if pause(0.008):
    c = pend
    pend = None
    if other_game(c, 'snake'):
     pend = c
     break
    if c.get('cfg') or c.get('snake'):
     apply(c)
     for k, reg in (('inv', 0x21), ('ninv', 0x20)):
      if c.get(k):
       tft.cmd(reg)
     if 'bgr' in c:
      tft.cmd(0x36, b'\x08' if c['bgr'] else b'\x00')
    else:
     break
   s = sw.value()
   pressed = s == 0 and lastsw == 1
   lastsw = s
   if pressed:
    if state in ('ready', 'over'):
     new_game()
     redraw()
     sound(s_start)
     glow((0, 40, 0))
     state = 'play'
     nxt = time.ticks_add(time.ticks_ms(), 500)
    elif state == 'play':
     state = 'pause'
     overlay('PAUSED', 'PRESS STICK')
    else:
     redraw()
     state = 'play'
     nxt = time.ticks_add(time.ticks_ms(), 400)
    post_reading({'st': state, 'sc': score, 'hi': best})
    continue
   if state != 'play':
    continue
   nd = stick()
   if nd != lastd:
    lastd = nd
    if nd:
     ref = queue[-1] if queue else d
     if nd != ref and (nd[0] != -ref[0] or nd[1] != -ref[1]) and len(queue) < 2:
      queue.append(nd)
      sound(s_turn)
   if time.ticks_diff(time.ticks_ms(), nxt) < 0:
    continue
   if queue:
    d = queue.pop(0)
   hx, hy = body[0]
   h = ((hx + d[0]) % GW, (hy + d[1]) % GH)
   tail = body[-1]
   eat = h == food
   if h in occ and not (h == tail and not eat):
    state = 'over'
    if score > best:
     best = score
    header(score, best)
    sound(s_over)
    glow((60, 0, 0))
    overlay('GAME OVER', 'PRESS STICK')
    post_reading({'st': 'over', 'sc': score, 'hi': best})
    continue
   cell(hx, hy, bodyc)
   body.insert(0, h)
   occ.add(h)
   cell(h[0], h[1], headc)
   if eat:
    score += 1
    place()
    cell(food[0], food[1], foodc)
    header(score, best)
    sound(s_eat)
    flash((60, 25, 0))
    post_reading({'st': 'play', 'sc': score, 'hi': max(best, score)})
   else:
    body.pop()
    if tail != h:
     occ.discard(tail)
    cell(tail[0], tail[1], bgc)
   nxt = time.ticks_add(time.ticks_ms(), max(110, 260 - 6 * score))
   if time.ticks_diff(time.ticks_ms(), last) > 25000:
    post_reading({'st': 'play', 'sc': score, 'hi': max(best, score)})
 except Exception as e:
  hwmsg = 'error: ' + str(e)[:60]
 finally:
  if tft:
   tft.close()
  if snd:
   snd.close()
  act = ''
  try:
   post_reading()
  except Exception:
   pass
def pong(c0):
 global act, pend, hwmsg
 cfg = {'fx': 0, 'fy': 0, 'sw': 0}
 tft = None
 try:
  act = 'pong'
  glow((0, 10, 60))
  hwmsg = 'starting'
  post_reading({'st': 'starting', 'sc': 0, 'op': 0})
  tft = Tft()
  tft.clear(BG)
  tft.bl(1)
  hwmsg = 'tft:ok'
  sw = VPin()
  cx = sum(adc0(JX) for _ in range(8)) // 8
  cy = sum(adc0(JY) for _ in range(8)) // 8
  PW, PH, BS, WIN = 48, 6, 8, 5
  PYC, PYP = 14, 300
  def apply(c):
   for k in ('fx', 'fy', 'sw'):
    if k in c:
     cfg[k] = 1 if c[k] else 0
  def axis():
   x = adc(JX) - cx
   y = adc(JY) - cy
   if cfg['sw']:
    x = y
   if cfg['fx']:
    x = -x
   return x
  def scores():
   tft.text('%d' % cs, 6, 140, FG, BG, 3)
   tft.text('%d' % ps, 6, 168, HEAD, BG, 3)
  def full():
   tft.clear(BG)
   tft.rect(ex, PYC, PW, PH, FG)
   tft.rect(px, PYP, PW, PH, HEAD)
   tft.rect(bx, by, BS, BS, FOOD)
   scores()
  def overlay(a, b, sc_a=3):
   tft.text(a, (240 - 8 * len(a) * sc_a) // 2, 90, FG, BG, sc_a)
   tft.text(b, (240 - 8 * len(b) * 2) // 2, 230, FG, BG, 2)
  def serve(toward):
   nonlocal bx, by, bvx, bvy
   bx, by = 116.0, 156.0
   bvx = float(rnd(5) - 2) or 1.0
   bvy = 4.0 * toward
  apply(c0)
  ps = cs = 0
  px = ex = 96.0
  bx = by = 0.0
  bvx = bvy = 0.0
  serve(1)
  state = 'ready'
  lastsw = 1
  nxt = 0
  hold = 0
  full()
  overlay('PONG', 'PRESS STICK', 5)
  post_reading({'st': 'ready', 'sc': 0, 'op': 0})
  while True:
   if pause(0.004):
    c = pend
    pend = None
    if other_game(c, 'pong'):
     pend = c
     break
    if c.get('cfg') or c.get('pong'):
     apply(c)
    else:
     break
   s = sw.value()
   pressed = s == 0 and lastsw == 1
   lastsw = s
   if pressed:
    if state in ('ready', 'over'):
     ps = cs = 0
     px = ex = 96.0
     serve(1)
     full()
     state = 'play'
     nxt = time.ticks_add(time.ticks_ms(), 600)
    elif state == 'play':
     state = 'pause'
     overlay('PAUSED', 'PRESS STICK')
    else:
     full()
     state = 'play'
     nxt = time.ticks_add(time.ticks_ms(), 400)
    post_reading({'st': state, 'sc': ps, 'op': cs})
    continue
   if state != 'play':
    continue
   if time.ticks_diff(time.ticks_ms(), nxt) < 0:
    continue
   nxt = time.ticks_add(time.ticks_ms(), 30)
   opx, oex = px, ex
   obx, oby = bx, by
   a = axis()
   if abs(a) > 250:
    px = max(0.0, min(240.0 - PW, px + a / 2000 * 10))
   tgt = bx + BS / 2 - PW / 2
   if abs(tgt - ex) > 5:
    ex = max(0.0, min(240.0 - PW, ex + (2.8 if tgt > ex else -2.8)))
   nbx = bx + bvx
   nby = by + bvy
   if nbx < 0:
    nbx = -nbx
    bvx = -bvx
   elif nbx > 240 - BS:
    nbx = 2 * (240 - BS) - nbx
    bvx = -bvx
   if bvy > 0 and nby + BS >= PYP and by + BS <= PYP + PH and nbx + BS > px and nbx < px + PW:
    nby = PYP - BS
    bvy = -min(abs(bvy) + 0.4, 9.0)
    bvx = (nbx + BS / 2 - (px + PW / 2)) / (PW / 2) * 5
    if abs(bvx) < 0.6:
     bvx = 0.6 if bvx >= 0 else -0.6
   elif bvy < 0 and nby <= PYC + PH and by >= PYC and nbx + BS > ex and nbx < ex + PW:
    nby = PYC + PH
    bvy = min(abs(bvy) + 0.4, 9.0)
    bvx = (nbx + BS / 2 - (ex + PW / 2)) / (PW / 2) * 5
    if abs(bvx) < 0.6:
     bvx = 0.6 if bvx >= 0 else -0.6
   bx, by = nbx, nby
   tft.rect(obx, oby, BS, BS, BG)
   if int(opx) != int(px) or int(oex) != int(ex):
    tft.rect(opx, PYP, PW, PH, BG)
    tft.rect(oex, PYC, PW, PH, BG)
   tft.rect(ex, PYC, PW, PH, FG)
   tft.rect(px, PYP, PW, PH, HEAD)
   if by > 316 or by < 4:
    if by > 316:
     cs += 1
     flash((60, 0, 0), 400)
    else:
     ps += 1
     flash((0, 40, 0), 400)
    scores()
    if ps >= WIN or cs >= WIN:
     state = 'over'
     glow((0, 40, 0) if ps > cs else (60, 0, 0))
     overlay('YOU WIN' if ps > cs else 'YOU LOSE', 'PRESS STICK')
     post_reading({'st': 'over', 'sc': ps, 'op': cs})
    else:
     post_reading({'st': 'play', 'sc': ps, 'op': cs})
     serve(1 if by > 316 else -1)
     tft.rect(0, 100, 240, 120, BG)
     tft.rect(ex, PYC, PW, PH, FG)
     tft.rect(px, PYP, PW, PH, HEAD)
     scores()
     nxt = time.ticks_add(time.ticks_ms(), 700)
    continue
   tft.rect(bx, by, BS, BS, FOOD)
   if bx < 36 and 130 < by < 200:
    scores()
   if time.ticks_diff(time.ticks_ms(), last) > 25000:
    post_reading({'st': 'play', 'sc': ps, 'op': cs})
 except Exception as e:
  hwmsg = 'error: ' + str(e)[:60]
 finally:
  if tft:
   tft.close()
  act = ''
  try:
   post_reading()
  except Exception:
   pass
def racer(c0):
 global act, pend, hwmsg
 cfg = {'fx': 0, 'fy': 0, 'sw': 0}
 tft = None
 try:
  act = 'racer'
  glow((45, 35, 0))
  hwmsg = 'starting'
  post_reading({'st': 'starting', 'sc': 6, 'op': 0})
  tft = Tft()
  tft.clear(BLACK)
  tft.bl(1)
  hwmsg = 'tft:ok'
  sw = VPin()
  cx = sum(adc0(JX) for _ in range(8)) // 8
  cy = sum(adc0(JY) for _ in range(8)) // 8
  TH, LEN, PY, CW, CH, RL, RR = 292, 5000, 206, 22, 36, 36, 204
  car_p = memoryview(make_car(BLUE, ORANGE))
  cars = [memoryview(make_car(a, LINE)) for a in (rgb(220, 40, 40), rgb(230, 190, 40), rgb(40, 170, 80), rgb(150, 70, 200), rgb(235, 235, 235))]
  ban = memoryview(make_banana())
  kmv = strip(8, 32, TH, lambda r: KY if r < 16 else KB)
  lmv = strip(4, 64, TH, lambda r: LINE if r < 28 else ROAD)
  ymv = strip(6, 16, TH, lambda r: KY if r < 8 else rgb(190, 150, 20))
  drawn = []
  def apply(c):
   for k in ('fx', 'fy', 'sw'):
    if k in c:
     cfg[k] = 1 if c[k] else 0
  def axes():
   x = adc(JX) - cx
   y = adc(JY) - cy
   if cfg['sw']:
    x, y = y, x
   if cfg['fx']:
    x = -x
   if cfg['fy']:
    y = -y
   return x, y
  def sprite(mv, w, h, x, y):
   x = int(x)
   y = int(y)
   y0 = max(0, y)
   y1 = min(TH, y + h)
   if y1 <= y0 or x < 0 or x + w > 240:
    return
   tft.blit(x, y0, w, y1 - y0, mv[(y0 - y) * w * 2:(y1 - y) * w * 2])
   drawn.append((x, y0, w, y1 - y0))
  def hud():
   tft.text('RANK %d/6' % rank, 4, 300, KY, BLACK, 2)
   tft.text('%3d%%' % int(dist * 100 / LEN), 176, 300, FG, BLACK, 2)
  def scene():
   for x, y, w, h in drawn:
    tft.rect(x, y, w, h, ROAD)
   del drawn[:]
   o = (-int(dist)) % 32
   tft.blit(28, 0, 8, TH, kmv[o * 16:(o + TH) * 16])
   tft.blit(204, 0, 8, TH, kmv[o * 16:(o + TH) * 16])
   o = (-int(dist)) % 64
   tft.blit(76, 0, 4, TH, lmv[o * 8:(o + TH) * 8])
   tft.blit(160, 0, 4, TH, lmv[o * 8:(o + TH) * 8])
   o = (-int(dist)) % 16
   tft.blit(117, 0, 6, TH, ymv[o * 12:(o + TH) * 12])
   for i in range(len(bpos)):
    y = PY - (bpos[i] - dist)
    if -12 < y < TH:
     sprite(ban, 12, 12, bx[i], y)
   for i in range(5):
    y = PY - (rpos[i] - dist)
    if -CH < y < TH:
     sprite(cars[i], CW, CH, rx[i], y)
   sprite(car_p, CW, CH, px, PY)
  def static():
   tft.clear(BLACK)
   tft.rect(0, 0, 28, TH, TEAL)
   tft.rect(RL, 0, RR - RL, TH, ROAD)
   for by_ in range(0, TH, 7):
    for bc in range(4):
     tft.rect(212 + bc * 7, by_, 7, min(7, TH - by_), CROWD[(bc * 3 + (by_ // 7) * 5) % 5])
   for ty in range(10, TH - 20, 46):
    tft.rect(11, ty + 14, 6, 8, rgb(110, 70, 30))
    tft.rect(5, ty, 18, 16, rgb(30, 140, 60))
    tft.rect(8, ty - 4, 12, 6, rgb(50, 175, 80))
   tft.rect(RL - 3, 0, 3, TH, LINE)
   tft.rect(RR, 0, 3, TH, LINE)
  def overlay(a, b, sc_a=3):
   tft.text(a, (240 - 8 * len(a) * sc_a) // 2, 70, KY, ROAD, sc_a)
   tft.text(b, (240 - 8 * len(b) * 2) // 2, 150, LINE, ROAD, 2)
  def reset():
   nonlocal dist, spd, px, slip, rank, fr
   dist = 0.0
   spd = 0.0
   px = float((RL + RR - CW) // 2)
   slip = 0
   fr = 0
   for i in range(5):
    rpos[i] = 60.0 + i * 55
    rs[i] = 5.2 + i * 0.3
    rx[i] = float(RL + 12 + (i % 4) * 40)
    rt[i] = rx[i]
   for i in range(len(bpos)):
    bpos[i] = 500.0 + rnd(LEN - 800)
    bx[i] = float(RL + 6 + rnd(RR - RL - 24))
   rank = 6
  apply(c0)
  dist = spd = 0.0
  px = 0.0
  slip = fr = 0
  rank = 6
  rpos = [0.0] * 5
  rs = [0.0] * 5
  rx = [0.0] * 5
  rt = [0.0] * 5
  bpos = [0.0] * 12
  bx = [0.0] * 12
  reset()
  static()
  hud()
  scene()
  overlay('KART', 'PRESS STICK', 5)
  state = 'ready'
  lastsw = 1
  nxt = 0
  cnt = 0
  post_reading({'st': 'ready', 'sc': 6, 'op': 0})
  while True:
   if pause(0.003):
    c = pend
    pend = None
    if other_game(c, 'racer'):
     pend = c
     break
    if c.get('cfg') or c.get('racer'):
     apply(c)
    else:
     break
   s = sw.value()
   pressed = s == 0 and lastsw == 1
   lastsw = s
   if pressed:
    if state in ('ready', 'over'):
     reset()
     static()
     hud()
     scene()
     state = 'count'
     cnt = 3
     nxt = time.ticks_ms()
    elif state == 'play':
     state = 'pause'
     overlay('PAUSED', 'PRESS STICK')
    else:
     state = 'play'
     nxt = time.ticks_ms()
    post_reading({'st': state, 'sc': rank, 'op': int(dist * 100 / LEN)})
    continue
   if time.ticks_diff(time.ticks_ms(), nxt) < 0:
    continue
   if state == 'count':
    tft.text('GO!' if cnt == 0 else str(cnt), 120 - (12 * (3 if cnt == 0 else 1)) * 2, 90, KY, ROAD, 6 if cnt else 4)
    nxt = time.ticks_add(time.ticks_ms(), 800)
    if cnt == 0:
     state = 'play'
     post_reading({'st': 'play', 'sc': rank, 'op': 0})
    cnt -= 1 if cnt else 0
    continue
   if state != 'play':
    continue
   nxt = time.ticks_add(time.ticks_ms(), 25)
   fr += 1
   ax, ay = axes()
   if abs(ax) > 250:
    px = max(RL + 3.0, min(RR - CW - 3.0, px + ax / 2000 * 11))
   tgt = 6.0
   if ay < -700:
    tgt = 9.0
   elif ay > 700:
    tgt = 3.0
   if slip > 0:
    slip -= 1
    tgt = 2.5
   spd += max(-0.7, min(0.35, tgt - spd))
   dist += spd
   for i in range(5):
    rs[i] = max(4.8, min(6.9, rs[i] + (rnd(21) - 10) * 0.01))
    if rpos[i] - dist > 500:
     rs[i] = min(rs[i], 5.4)
    elif dist - rpos[i] > 300:
     rs[i] = max(rs[i], 6.6)
    rpos[i] += rs[i]
    if fr % 90 == i * 17:
     rt[i] = float(RL + 3 + rnd(RR - RL - CW - 6))
    rx[i] += max(-2.0, min(2.0, rt[i] - rx[i]))
    dy = rpos[i] - dist
    if abs(rx[i] - px) < CW - 2 and -CH + 4 < dy < CH - 4:
     if dy > 0:
      dist = rpos[i] - (CH - 4)
      spd = min(spd, rs[i]) * 0.9
     else:
      rpos[i] = dist - (CH - 4)
      rs[i] = max(4.8, rs[i] * 0.9)
     px = max(RL + 3.0, min(RR - CW - 3.0, px + (3 if px >= rx[i] else -3)))
   for i in range(len(bpos)):
    dyb = bpos[i] - dist
    if -20 < dyb < 24 and abs(bx[i] + 6 - (px + 11)) < 14:
     slip = 30
     flash((60, 0, 0), 400)
     bpos[i] = -9999.0
   scene()
   nr = 1 + sum(1 for i in range(5) if rpos[i] > dist)
   if dist >= LEN:
    rank = nr
    hud()
    state = 'over'
    glow((0, 40, 0))
    overlay('FINISH', 'RANK %d/6' % rank, 4)
    post_reading({'st': 'over', 'sc': rank, 'op': 100})
    continue
   if nr != rank or fr % 15 == 0:
    changed = nr != rank
    rank = nr
    hud()
    if changed:
     post_reading({'st': 'play', 'sc': rank, 'op': int(dist * 100 / LEN)})
   if time.ticks_diff(time.ticks_ms(), last) > 25000:
    post_reading({'st': 'play', 'sc': rank, 'op': int(dist * 100 / LEN)})
 except Exception as e:
  hwmsg = 'error: ' + str(e)[:60]
 finally:
  if tft:
   tft.close()
  act = ''
  try:
   post_reading()
  except Exception:
   pass
def menu(c0):
 global act, pend, hwmsg, hold0
 tft = None
 try:
  act = 'menu'
  glow((30, 18, 4))
  pass
  post_reading({'st': 'menu', 'sc': 0, 'op': 0})
  tft = Tft()
  tft.clear(BLACK)
  tft.bl(1)
  sw = VPin()
  cy = sum(adc0(JY) for _ in range(8)) // 8
  HOME = ['Snake', 'Pong', 'Kart', 'Invaders', 'Breakout', 'Tetris', 'Asteroids', 'Globe', 'Settings']
  SUB = ['Flip L/R', 'Flip U/D', 'Swap XY', 'Sound', 'Stick', 'Back']
  SUBK = ['fx', 'fy', 'sw', 'sd', 'js', None]
  page = 0
  items = HOME
  keys = [None] * len(HOME)
  sel = 0
  off = 0
  def row(i):
   t = items[i]
   k = keys[i]
   lab = t if not k else '%s %s' % (t, 'ON' if SET[k] else 'off')
   on = i == sel
   if len(lab) > 9:
    if on:
     loop = lab + '   '
     o = off % len(loop)
     lab = (loop + loop)[o:o + 9]
    else:
     lab = lab[:9]
   lab = (lab + ' ' * 9)[:9]
   tft.text(lab, 8, 48 + i * 28, BLACK if on else FG, FG if on else BLACK, 3)
  def draw():
   tft.text('MENU    ' if page == 0 else 'SETTINGS', 8, 8, KY, BLACK, 3)
   for i in range(len(items)):
    row(i)
  draw()
  lastsw = 0
  lastm = 0
  tick = t0 = time.ticks_ms()
  while True:
   if pause(0.01):
    c = pend
    pend = None
    if c.get('menu'):
     continue
    pend = c
    break
   s = sw.value()
   pressed = s == 0 and lastsw == 1
   lastsw = 1 if time.ticks_diff(time.ticks_ms(), t0) < 600 else s
   y = adc(JY) - cy
   m = 1 if y > 900 else (-1 if y < -900 else 0)
   if m and m != lastm:
    sel = (sel + m) % len(items)
    off = 0
    draw()
   lastm = m
   if time.ticks_diff(time.ticks_ms(), tick) > 250:
    tick = time.ticks_ms()
    off += 1
    if len(items[sel]) + 4 > 9:
     row(sel)
   if pressed:
    k = keys[sel]
    if k:
     SET[k] = 0 if SET[k] else 1
     save_set()
     draw()
    elif items[sel] == 'Settings' or items[sel] == 'Back':
     page = 1 - page
     items = SUB if page else HOME
     keys = SUBK if page else [None] * len(HOME)
     sel = 0
     off = 0
     tft.clear(BLACK)
     draw()
    else:
     pend = {('snake', 'pong', 'racer', 'invaders', 'breakout', 'tetris', 'asteroids', 'globe')[sel]: 1, 'cfg': 1}
     pend.update(SET)
     break
 except Exception as e:
  hwmsg = 'error: ' + str(e)[:60]
 finally:
  if tft:
   tft.close()
  act = ''
  hold0 = 0
  try:
   post_reading()
  except Exception:
   pass
def make_alien(col):
 buf = bytearray(20 * 14 * 2)
 fb = framebuf.FrameBuffer(buf, 20, 14, framebuf.RGB565)
 c = swap16(col)
 fb.fill(0)
 fb.fill_rect(4, 0, 12, 2, c)
 fb.fill_rect(1, 2, 18, 7, c)
 fb.fill_rect(4, 4, 3, 3, 0)
 fb.fill_rect(13, 4, 3, 3, 0)
 for x in (2, 7, 12, 16):
  fb.fill_rect(x, 9, 2, 5, c)
 return memoryview(buf)
def make_ship():
 buf = bytearray(22 * 12 * 2)
 fb = framebuf.FrameBuffer(buf, 22, 12, framebuf.RGB565)
 c = swap16(BODY)
 fb.fill(0)
 fb.fill_rect(9, 0, 4, 4, swap16(HEAD))
 fb.fill_rect(2, 4, 18, 5, c)
 fb.fill_rect(0, 8, 22, 4, c)
 return memoryview(buf)
def invaders(c0):
 global act, pend, hwmsg
 cfg = {'fx': 0, 'fy': 0, 'sw': 0}
 tft = None
 try:
  act = 'invaders'
  glow((30, 0, 45))
  hwmsg = 'starting'
  post_reading({'st': 'starting', 'sc': 0, 'hi': 0})
  tft = Tft()
  tft.clear(BLACK)
  tft.bl(1)
  hwmsg = 'tft:ok'
  sw = VPin()
  cx = sum(adc0(JX) for _ in range(8)) // 8
  cy = sum(adc0(JY) for _ in range(8)) // 8
  COLS, ROWS, SX, SY, AW, AH, SHY = 6, 4, 32, 24, 20, 14, 292
  spr = [make_alien(c) for c in (rgb(230, 60, 60), KY, FG, rgb(90, 170, 255))]
  shipspr = make_ship()
  alive = []
  ax = ay = 0
  dirx = 6
  shipx = 109.0
  pb = None
  eb = []
  lives = 3
  score = best = level = 0
  state = 'ready'
  lastsw = 1
  def apply(c):
   for k in ('fx', 'fy', 'sw'):
    if k in c:
     cfg[k] = 1 if c[k] else 0
  def axis():
   x = adc(JX) - cx
   y = adc(JY) - cy
   if cfg['sw']:
    x = y
   if cfg['fx']:
    x = -x
   return x
  def header():
   tft.text('SC%4d L%d' % (score, level + 1), 4, 4, FG, BLACK, 2)
   tft.text('x%d' % lives, 204, 4, KY, BLACK, 2)
  def pos(r, c):
   return ax + c * SX, ay + r * SY
  def draw_all():
   tft.clear(BLACK)
   for r in range(ROWS):
    for c in range(COLS):
     if alive[r][c]:
      x, y = pos(r, c)
      tft.blit(x, y, AW, AH, spr[r])
   tft.blit(int(shipx), SHY, 22, 12, shipspr)
   header()
  def newwave():
   nonlocal alive, ax, ay, dirx, pb, eb
   alive = [[True] * COLS for _ in range(ROWS)]
   ax = 20
   ay = 34 + min(level, 5) * 8
   dirx = 6
   pb = None
   eb = []
  def count():
   return sum(1 for r in alive for v in r if v)
  def overlay(a, b, sc_a=3):
   tft.text(a, (240 - 8 * len(a) * sc_a) // 2, 130, KY, BLACK, sc_a)
   tft.text(b, (240 - 8 * len(b) * 2) // 2, 190, FG, BLACK, 2)
  def hit_ship(ex):
   return SHY - 8 < ex[1] < SHY + 12 and shipx - 2 < ex[0] < shipx + 22
  apply(c0)
  newwave()
  draw_all()
  overlay('INVADERS', 'PRESS STICK', 3)
  post_reading({'st': 'ready', 'sc': 0, 'hi': 0})
  nxt_a = nxt_f = nxt_e = 0
  while True:
   if pause(0.003):
    c = pend
    pend = None
    if other_game(c, 'invaders'):
     pend = c
     break
    if c.get('cfg') or c.get('invaders'):
     apply(c)
    else:
     break
   s = sw.value()
   pressed = s == 0 and lastsw == 1
   lastsw = s
   now = time.ticks_ms()
   if pressed:
    if state in ('ready', 'over'):
     score = level = 0
     lives = 3
     shipx = 109.0
     newwave()
     draw_all()
     state = 'play'
     nxt_a = time.ticks_add(now, 600)
     nxt_e = time.ticks_add(now, 1200)
     post_reading({'st': 'play', 'sc': 0, 'hi': best})
    elif pb is None:
     pb = [shipx + 10, SHY - 10]
     tft.rect(pb[0], pb[1], 2, 8, HEAD)
    continue
   if state != 'play' or time.ticks_diff(now, nxt_f) < 0:
    continue
   nxt_f = time.ticks_add(now, 33)
   a = axis()
   if abs(a) > 250:
    ox = shipx
    shipx = max(0.0, min(218.0, shipx + a / 2000 * 9))
    if int(ox) != int(shipx):
     tft.rect(ox, SHY, 22, 12, BLACK)
     tft.blit(int(shipx), SHY, 22, 12, shipspr)
   if pb:
    tft.rect(pb[0], pb[1], 2, 8, BLACK)
    pb[1] -= 10
    if pb[1] < 22:
     pb = None
    else:
     gone = False
     for r in range(ROWS):
      for c in range(COLS):
       if alive[r][c]:
        x, y = pos(r, c)
        if x - 2 < pb[0] < x + AW and y < pb[1] < y + AH:
         alive[r][c] = False
         tft.rect(x, y, AW, AH, BLACK)
         score += 10 * (ROWS - r)
         gone = True
         flash((50, 50, 50), 100)
         break
      if gone:
       break
     if gone:
      pb = None
      header()
      if count() == 0:
       level += 1
       flash((0, 40, 0), 500)
       for e in eb:
        tft.rect(e[0], e[1], 3, 8, BLACK)
       newwave()
       draw_all()
       nxt_a = time.ticks_add(now, 800)
       post_reading({'st': 'play', 'sc': score, 'hi': max(best, score)})
       continue
     else:
      tft.rect(pb[0], pb[1], 2, 8, HEAD)
   for e in eb[:]:
    tft.rect(e[0], e[1], 3, 8, BLACK)
    e[1] += 5 + min(level, 4)
    if e[1] > 316:
     eb.remove(e)
    elif hit_ship(e):
     eb.remove(e)
     lives -= 1
     flash((60, 0, 0), 400)
     header()
     tft.rect(shipx, SHY, 22, 12, FOOD)
     mos.sleep(0.25)
     tft.blit(int(shipx), SHY, 22, 12, shipspr)
     if lives <= 0:
      state = 'over'
      best = max(best, score)
      glow((60, 0, 0))
      overlay('GAME OVER', 'PRESS STICK')
      post_reading({'st': 'over', 'sc': score, 'hi': best})
      break
    else:
     tft.rect(e[0], e[1], 3, 8, FOOD)
   if state != 'play':
    continue
   if time.ticks_diff(now, nxt_e) >= 0 and len(eb) < 3 + level:
    nxt_e = time.ticks_add(now, max(350, 900 - level * 120))
    c = rnd(COLS)
    for r in range(ROWS - 1, -1, -1):
     if alive[r][c]:
      x, y = pos(r, c)
      eb.append([x + 9, y + AH])
      break
   if time.ticks_diff(now, nxt_a) >= 0:
    n = count()
    nxt_a = time.ticks_add(now, max(60, 40 + n * 18 - level * 20))
    cols = [c for c in range(COLS) if any(alive[r][c] for r in range(ROWS))]
    lo = ax + min(cols) * SX
    hi = ax + max(cols) * SX + AW
    drop = (dirx > 0 and hi + dirx > 236) or (dirx < 0 and lo + dirx < 4)
    for r in range(ROWS):
     for c in range(COLS):
      if alive[r][c]:
       x, y = pos(r, c)
       tft.rect(x, y, AW, AH, BLACK)
    if drop:
     dirx = -dirx
     ay += 10
    else:
     ax += dirx
    low = 0
    for r in range(ROWS):
     for c in range(COLS):
      if alive[r][c]:
       x, y = pos(r, c)
       tft.blit(x, y, AW, AH, spr[r])
       low = max(low, y + AH)
    if low >= SHY:
     state = 'over'
     best = max(best, score)
     glow((60, 0, 0))
     overlay('INVADED', 'PRESS STICK')
     post_reading({'st': 'over', 'sc': score, 'hi': best})
   if time.ticks_diff(time.ticks_ms(), last) > 25000:
    post_reading({'st': 'play', 'sc': score, 'hi': max(best, score)})
 except Exception as e:
  hwmsg = 'error: ' + str(e)[:60]
 finally:
  if tft:
   tft.close()
  act = ''
  try:
   post_reading()
  except Exception:
   pass
def sound_try(i2c, ad, mclk, bits, sdpin):
 pa = Pin(48, Pin.OUT, value=0)
 pwm = None
 i2s = None
 try:
  w = lambda r, v: i2c.writeto_mem(ad, r, bytes([v]))
  if mclk == 'pwm':
   pwm = PWM(Pin(38), freq=4096000, duty_u16=32768)
  i2s = I2S(0, sck=Pin(14), ws=Pin(13), sd=Pin(sdpin), mode=I2S.TX, bits=bits, format=I2S.STEREO, rate=16000, ibuf=32000)
  i2s.write(bytes(4096))
  w(0x00, 0x1F)
  time.sleep_ms(20)
  w(0x00, 0x00)
  w(0x00, 0x80)
  if mclk == 'pwm':
   r1, r2 = 0x3F, 0x00
  else:
   r1, r2 = 0xBF, (0x10 if bits == 32 else 0x18)
  fmt = 0x10 if bits == 32 else 0x0C
  for r, v in ((0x44, 0x08), (0x01, r1), (0x02, r2), (0x03, 0x10), (0x16, 0x24), (0x04, 0x10), (0x05, 0x00), (0x06, 0x03), (0x07, 0x00), (0x08, 0xFF), (0x09, fmt), (0x0A, fmt), (0x0B, 0x00), (0x0C, 0x00), (0x10, 0x1F), (0x11, 0x7F), (0x0D, 0x01), (0x0E, 0x02), (0x12, 0x00), (0x13, 0x10), (0x1C, 0x6A), (0x37, 0x08), (0x31, 0x00), (0x32, 0xE0)):
   w(r, v)
  pa(1)
  amp = 24000
  if bits == 32:
   smp = [amp << 16] * 8 + [-amp << 16] * 8
   one = struct.pack('<64i', *[x for v in smp for x in (v, v)])
  else:
   smp = [amp] * 8 + [-amp] * 8
   one = struct.pack('<32h', *[x for v in smp for x in (v, v)])
  i2s.write(one * 1500)
  mos.sleep(1.6)
 finally:
  for f in (lambda: pa(0), lambda: i2s.deinit(), lambda: pwm.deinit()):
   try:
    f()
   except Exception:
    pass
def soundlab():
 global act, hwmsg
 act = 'soundlab'
 tft = None
 try:
  tft = Tft()
  tft.clear(BLACK)
  tft.bl(1)
  i2c = I2C(0, scl=Pin(2), sda=Pin(1), freq=100000)
  ad = 0x18 if 0x18 in i2c.scan() else 0x19
  n = 0
  for mclk in ('pwm', 'bclk'):
   for bits in (16, 32):
    for sdpin in (12, 45):
     n += 1
     hwmsg = 'try %d %s %d-bit pin%d' % (n, mclk, bits, sdpin)
     post_reading()
     tft.clear(BLACK)
     tft.text('TRY %d' % n, 40, 120, KY, BLACK, 5)
     try:
      sound_try(i2c, ad, mclk, bits, sdpin)
     except Exception as e:
      hwmsg = 'try %d err %s' % (n, str(e)[:30])
      post_reading()
     mos.sleep(0.8)
  hwmsg = 'soundlab done'
 except Exception as e:
  hwmsg = 'lab err ' + str(e)[:50]
 finally:
  if tft:
   tft.close()
  act = ''
class Arc:
 def __init__(self, name, c0, col):
  global act, hwmsg
  self.name = name
  self.cfg = {'fx': 0, 'fy': 0, 'sw': 0}
  self.tft = None
  self.apply(c0)
  act = name
  hwmsg = 'starting'
  glow(col)
  post_reading({'st': 'starting', 'sc': 0, 'hi': 0})
  self.tft = Tft()
  self.tft.clear(BLACK)
  self.tft.bl(1)
  hwmsg = 'tft:ok'
  self.sw = VPin()
  self.cx = sum(adc0(JX) for _ in range(8)) // 8
  self.cy = sum(adc0(JY) for _ in range(8)) // 8
  self.lastsw = 1
 def apply(self, c):
  for k in ('fx', 'fy', 'sw'):
   if k in c:
    self.cfg[k] = 1 if c[k] else 0
 def axes(self):
  x = adc(JX) - self.cx
  y = adc(JY) - self.cy
  if self.cfg['sw']:
   x, y = y, x
  if self.cfg['fx']:
   x = -x
  if self.cfg['fy']:
   y = -y
  return x, y
 def tick(self):
  global pend
  if pause(0.003):
   c = pend
   pend = None
   if other_game(c, self.name):
    pend = c
    return 'quit'
   if c.get('cfg') or c.get(self.name):
    self.apply(c)
   else:
    return 'quit'
  s = self.sw.value()
  p = s == 0 and self.lastsw == 1
  self.lastsw = s
  return 'press' if p else ''
 def head(self, left, right):
  self.tft.text((left + ' ' * 10)[:10], 4, 4, FG, BLACK, 2)
  self.tft.text((' ' * 4 + right)[-4:], 176, 4, KY, BLACK, 2)
 def overlay(self, a, b, y=130, sc=3):
  self.tft.text(a, (240 - 8 * len(a) * sc) // 2, y, KY, BLACK, sc)
  self.tft.text(b, (240 - 8 * len(b) * 2) // 2, y + 60, FG, BLACK, 2)
 def keepalive(self, st, sc, hi):
  if time.ticks_diff(time.ticks_ms(), last) > 25000:
   post_reading({'st': st, 'sc': sc, 'hi': hi})
def run(name, col, fn, c0):
 global act, hwmsg
 a = None
 try:
  a = Arc(name, c0, col)
  fn(a)
 except Exception as e:
  hwmsg = 'error: ' + repr(e)[:60]
  try:
   a.tft.clear(BLACK)
   t_ = repr(e)
   for q_ in range(0, 60, 15):
    a.tft.text(t_[q_:q_ + 15], 4, 100 + q_ * 2, KY, BLACK, 2)
   post_reading({'hw': hwmsg})
   mos.sleep(10)
  except Exception:
   pass
 finally:
  if a and a.tft:
   a.tft.close()
  act = ''
  try:
   post_reading()
  except Exception:
   pass
def box(tft, x, y, w, h, col):
 x0 = max(0, x)
 x1 = min(240, x + w)
 y0 = max(0, y)
 y1 = min(320, y + h)
 if x1 > x0 and y1 > y0:
  tft.blit(x0, y0, x1 - x0, y1 - y0, struct.pack('>H', col) * ((x1 - x0) * (y1 - y0)))
def breakout(a):
 tft = a.tft
 PW, PY = 44, 300
 cols = [rgb(230, 60, 60), rgb(240, 140, 30), KY, FG, rgb(90, 170, 255)]
 bricks = [[1] * 8 for _ in range(5)]
 px = 98.0
 bx = by = vx = vy = 0.0
 lives = 3
 score = best = level = 0
 state = 'ready'
 def brick(r, c):
  box(tft, c * 30 + 1, 40 + r * 12, 28, 10, cols[r] if bricks[r][c] else BLACK)
 def near(x, y):
  for r in range(max(0, int((y - 40) // 12)), min(5, int((y + 6 - 40) // 12) + 1)):
   for c in range(max(0, int(x // 30)), min(8, int((x + 6) // 30) + 1)):
    if bricks[r][c]:
     brick(r, c)
 def serve():
  nonlocal bx, by, vx, vy
  bx = px + 19
  by = PY - 8.0
  vx = (rnd(3) - 1) * 1.5 or 1.5
  vy = -(5.0 + min(level, 4) * 0.6)
 def full():
  tft.clear(BLACK)
  for r in range(5):
   for c in range(8):
    if bricks[r][c]:
     brick(r, c)
  tft.rect(px, PY, PW, 6, HEAD)
  tft.rect(bx, by, 6, 6, FOOD)
  a.head('SC%d' % score, 'x%d' % lives)
 serve()
 full()
 a.overlay('BREAKOUT', 'PRESS STICK', 150, 3)
 post_reading({'st': 'ready', 'sc': 0, 'hi': 0})
 nxt = 0
 while True:
  ev = a.tick()
  if ev == 'quit':
   break
  now = time.ticks_ms()
  if ev == 'press' and state != 'play':
   score = level = 0
   lives = 3
   bricks = [[1] * 8 for _ in range(5)]
   px = 98.0
   serve()
   glow((0, 40, 40))
   full()
   state = 'play'
   nxt = time.ticks_add(now, 700)
   post_reading({'st': 'play', 'sc': 0, 'hi': best})
   continue
  if state != 'play' or time.ticks_diff(now, nxt) < 0:
   continue
  nxt = time.ticks_add(now, 30)
  ax, _ = a.axes()
  if abs(ax) > 250:
   opx = px
   px = max(0.0, min(240.0 - PW, px + ax / 2000 * 11))
   if int(opx) != int(px):
    tft.rect(opx, PY, PW, 6, BLACK)
  tft.rect(bx, by, 6, 6, BLACK)
  near(bx, by)
  nx = bx + vx
  ny = by + vy
  if nx < 0:
   nx = 0.0
   vx = -vx
  elif nx > 234:
   nx = 234.0
   vx = -vx
  if ny < 22:
   ny = 22.0
   vy = -vy
  if vy > 0 and ny + 6 >= PY and by + 6 <= PY + 8 and nx + 6 > px and nx < px + PW:
   ny = PY - 6.0
   vy = -min(abs(vy) + 0.1, 9.0)
   vx = (nx + 3 - (px + PW / 2)) / (PW / 2) * 5
   if abs(vx) < 0.8:
    vx = 0.8 if vx >= 0 else -0.8
  r = int((ny + 3 - 40) // 12)
  c = int((nx + 3) // 30)
  if 0 <= r < 5 and 0 <= c < 8 and bricks[r][c]:
   bricks[r][c] = 0
   brick(r, c)
   vy = -vy
   score += 10 * (5 - r)
   flash((50, 50, 50), 80)
   a.head('SC%d' % score, 'x%d' % lives)
   if not any(any(row) for row in bricks):
    level += 1
    bricks = [[1] * 8 for _ in range(5)]
    serve()
    full()
    nxt = time.ticks_add(now, 800)
    post_reading({'st': 'play', 'sc': score, 'hi': max(best, score)})
    continue
  bx, by = nx, ny
  if by > 316:
   lives -= 1
   flash((60, 0, 0), 400)
   a.head('SC%d' % score, 'x%d' % lives)
   if lives <= 0:
    state = 'over'
    best = max(best, score)
    glow((60, 0, 0))
    a.overlay('GAME OVER', 'PRESS STICK', 150, 3)
    post_reading({'st': 'over', 'sc': score, 'hi': best})
    continue
   serve()
   nxt = time.ticks_add(now, 700)
  tft.rect(px, PY, PW, 6, HEAD)
  tft.rect(bx, by, 6, 6, FOOD)
  a.keepalive('play', score, max(best, score))
def flappy(a):
 tft = a.tft
 PW, GAP, GY = 34, 90, 300
 SKY = rgb(20, 60, 90)
 PIPE = rgb(60, 190, 70)
 state = 'ready'
 by = 150.0
 vy = 0.0
 pipes = []
 score = best = 0
 nxt = 0
 def bg():
  tft.clear(SKY)
  tft.rect(0, GY, 240, 20, rgb(120, 90, 40))
 def hud():
  tft.text('%3d' % score, 100, 302, BLACK, rgb(120, 90, 40), 2)
 def new():
  nonlocal pipes, by, vy, score
  by = 150.0
  vy = 0.0
  score = 0
  pipes = [[300, 60 + rnd(130), 0], [430, 60 + rnd(130), 0]]
  bg()
  hud()
  tft.rect(60, by, 16, 12, KY)
 new()
 a.overlay('FLAPPY', 'PRESS STICK', 110, 4)
 post_reading({'st': 'ready', 'sc': 0, 'hi': 0})
 while True:
  ev = a.tick()
  if ev == 'quit':
   break
  now = time.ticks_ms()
  if ev == 'press' and state != 'play':
   new()
   glow((20, 40, 0))
   state = 'play'
   nxt = time.ticks_add(now, 300)
   vy = -5.5
   post_reading({'st': 'play', 'sc': 0, 'hi': best})
   continue
  if state != 'play' or time.ticks_diff(now, nxt) < 0:
   continue
  nxt = time.ticks_add(now, 33)
  if ev == 'press':
   vy = -5.5
  oby = by
  vy += 0.55
  by += vy
  if by < 0:
   by = 0.0
   vy = 0.0
  box(tft, 60, int(oby), 16, 12, SKY)
  dead = by + 12 >= GY
  for p in pipes:
   ox = p[0]
   p[0] -= 3
   nx = p[0]
   gt = p[1]
   box(tft, ox + PW - 3, 0, 3, GY, SKY)
   box(tft, nx, 0, 3, gt, PIPE)
   box(tft, nx, gt + GAP, 3, GY - gt - GAP, PIPE)
   if nx < 76 and nx + PW > 60 and (by < gt or by + 12 > gt + GAP):
    dead = True
   if not p[2] and nx + PW < 60:
    p[2] = 1
    score += 1
    flash((60, 60, 0), 100)
    hud()
  if pipes[0][0] < -PW:
   pipes.pop(0)
   pipes.append([pipes[-1][0] + 130, 60 + rnd(130), 0])
  tft.blit(60, int(by), 16, 12, struct.pack('>H', KY) * 192)
  if dead:
   state = 'over'
   best = max(best, score)
   glow((60, 0, 0))
   a.overlay('GAME OVER', 'PRESS STICK', 110, 3)
   post_reading({'st': 'over', 'sc': score, 'hi': best})
   continue
  a.keepalive('play', score, max(best, score))
SHAPES = (
 ((-1, 0), (0, 0), (1, 0), (2, 0)),
 ((0, 0), (1, 0), (0, 1), (1, 1)),
 ((-1, 0), (0, 0), (1, 0), (0, 1)),
 ((0, 0), (1, 0), (-1, 1), (0, 1)),
 ((-1, 0), (0, 0), (0, 1), (1, 1)),
 ((-1, 0), (0, 0), (1, 0), (-1, 1)),
 ((-1, 0), (0, 0), (1, 0), (1, 1)),
)
def tetris(a):
 tft = a.tft
 TC = [rgb(80, 220, 230), rgb(240, 220, 60), rgb(180, 90, 220), rgb(90, 220, 90), rgb(230, 70, 70), rgb(70, 110, 230), rgb(240, 150, 40)]
 CS, OX, OY = 14, 10, 20
 grid = [[0] * 10 for _ in range(20)]
 shown = [[-1] * 10 for _ in range(20)]
 cur = None
 px = py = 0
 nxt_p = rnd(7)
 score = lines = 0
 best = 0
 state = 'ready'
 def cells(p, x, y):
  return [(x + dx, y + dy) for dx, dy in p[1]]
 def ok(p, x, y):
  for cx_, cy_ in cells(p, x, y):
   if cx_ < 0 or cx_ > 9 or cy_ > 19 or (cy_ >= 0 and grid[cy_][cx_]):
    return False
  return True
 def rot(p):
  if p[0] == 1:
   return p
  return (p[0], tuple((-dy, dx) for dx, dy in p[1]))
 def panel():
  tft.text('SCORE', 160, 24, KY, BLACK, 1)
  tft.text('%6d' % score, 160, 36, FG, BLACK, 2)
  tft.text('LINES', 160, 64, KY, BLACK, 1)
  tft.text('%6d' % lines, 160, 76, FG, BLACK, 2)
  tft.text('NEXT', 160, 110, KY, BLACK, 1)
  tft.rect(160, 124, 64, 40, BLACK)
  for dx, dy in SHAPES[nxt_p]:
   tft.rect(176 + dx * 12, 134 + dy * 12, 11, 11, TC[nxt_p])
 def render():
  view = [row[:] for row in grid]
  if cur:
   for cx_, cy_ in cells(cur, px, py):
    if 0 <= cy_ < 20:
     view[cy_][cx_] = cur[2] + 1
  for y in range(20):
   for x in range(10):
    v = view[y][x]
    if v != shown[y][x]:
     shown[y][x] = v
     tft.rect(OX + x * CS, OY + y * CS, CS - 1, CS - 1, TC[v - 1] if v else rgb(10, 18, 14))
 def spawn():
  nonlocal cur, px, py, nxt_p
  i = nxt_p
  nxt_p = rnd(7)
  cur = (i, SHAPES[i], i)
  px, py = 4, 0
  panel()
  return ok(cur, px, py)
 def frame():
  tft.clear(BLACK)
  tft.rect(OX - 3, OY - 3, 10 * CS + 5, 20 * CS + 5, FG if False else rgb(40, 120, 70))
  for y in range(20):
   for x in range(10):
    shown[y][x] = -1
  render()
  panel()
 def mk(i):
  return (i, SHAPES[i], i)
 tft.clear(BLACK)
 frame()
 a.overlay('TETRIS', 'PRESS STICK', 110, 3)
 post_reading({'st': 'ready', 'sc': 0, 'hi': 0})
 grav = 0
 lastx = 0
 mvt = 0
 drt = 0
 while True:
  ev = a.tick()
  if ev == 'quit':
   break
  now = time.ticks_ms()
  if ev == 'press' and state != 'play':
   grid = [[0] * 10 for _ in range(20)]
   score = lines = 0
   glow((40, 0, 40))
   nxt_p = rnd(7)
   spawn()
   frame()
   state = 'play'
   grav = time.ticks_add(now, 500)
   post_reading({'st': 'play', 'sc': 0, 'hi': best})
   continue
  if state != 'play':
   continue
  moved = False
  if ev == 'press' and cur:
   r = (cur[0], rot(cur)[1], cur[2]) if cur[0] != 1 else cur
   for k in (0, -1, 1, -2, 2):
    if ok(r, px + k, py):
     cur = r
     px += k
     moved = True
     break
  ax, ay = a.axes()
  d = 1 if ax > 900 else (-1 if ax < -900 else 0)
  if d and (d != lastx or time.ticks_diff(now, mvt) >= 0):
   if ok(cur, px + d, py):
    px += d
    moved = True
   mvt = time.ticks_add(now, 160 if d != lastx else 90)
  lastx = d
  soft = ay > 900
  drop = time.ticks_diff(now, grav) >= 0 or (soft and time.ticks_diff(now, drt) >= 0)
  if soft:
   drt = time.ticks_add(now, 50)
  if drop:
   grav = time.ticks_add(now, max(90, 520 - lines * 12))
   if ok(cur, px, py + 1):
    py += 1
    moved = True
   else:
    for cx_, cy_ in cells(cur, px, py):
     if cy_ >= 0:
      grid[cy_][cx_] = cur[2] + 1
    full_rows = [y for y in range(20) if all(grid[y])]
    if full_rows:
     for y in full_rows:
      del grid[y]
      grid.insert(0, [0] * 10)
     lines += len(full_rows)
     score += (0, 100, 300, 500, 800)[len(full_rows)]
     flash((50, 50, 50), 250)
     post_reading({'st': 'play', 'sc': score, 'hi': max(best, score)})
    cur = None
    render()
    if not spawn():
     state = 'over'
     best = max(best, score)
     glow((60, 0, 0))
     render()
     a.overlay('GAME OVER', 'PRESS STICK', 110, 3)
     post_reading({'st': 'over', 'sc': score, 'hi': best})
     continue
    moved = True
  if moved:
   render()
  a.keepalive('play', score, max(best, score))
def asteroids(a):
 import math
 tft = a.tft
 W, H, Y0 = 240, 300, 20
 buf = bytearray(W * H * 2)
 fb = framebuf.FrameBuffer(buf, W, H, framebuf.RGB565)
 C_A, C_S, C_B = swap16(FG), swap16(HEAD), swap16(KY)
 RAD = {3: 22, 2: 13, 1: 7}
 state = 'ready'
 sx = sy = svx = svy = sa = 0.0
 inv = 0
 ufo = None
 parts = []
 thr = 0
 C_U, C_F, C_E = swap16(rgb(255, 80, 80)), swap16(rgb(255, 140, 30)), swap16(rgb(255, 230, 120))
 rocks = []
 bul = []
 lives = 3
 score = best = wave = 0
 frm = 0
 def spawn_wave():
  nonlocal rocks
  rocks = []
  for i in range(3 + min(wave, 5)):
   if rnd(2):
    x, y = float(rnd(W)), float(rnd(2) * (H - 1))
   else:
    x, y = float(rnd(2) * (W - 1)), float(rnd(H))
   if abs(x - 120) < 60 and abs(y - 150) < 60:
    x = 5.0
   rocks.append([x, y, (rnd(21) - 10) / 6 or 0.7, (rnd(21) - 10) / 6 or -0.7, 3])
 def reset_ship():
  nonlocal sx, sy, svx, svy, sa
  sx, sy, svx, svy, sa = 120.0, 150.0, 0.0, 0.0, 0.0
 def draw():
  fb.fill(0)
  for r in rocks:
   sd = int(r[2] * 997 + r[3] * 613) & 0xffff
   R = RAD[r[4]]
   pts = []
   for i in range(9):
    q = 0.72 + 0.28 * (((sd + i * 7919) * (i + 3) * 31) % 8) / 7
    an = i * 0.698
    pts.append((int(r[0] + math.sin(an) * R * q), int(r[1] - math.cos(an) * R * q)))
   for i in range(9):
    p0 = pts[i]
    p1 = pts[(i + 1) % 9]
    fb.line(p0[0], p0[1], p1[0], p1[1], C_A)
  for b in bul:
   fb.fill_rect(int(b[0]), int(b[1]), 3, 3, C_B)
  if ufo:
   ux, uy = int(ufo[0]), int(ufo[1])
   fb.ellipse(ux, uy, 12, 4, C_U, True)
   fb.ellipse(ux, uy - 4, 6, 4, C_U)
   for q in ufo[4]:
    fb.fill_rect(int(q[0]), int(q[1]), 3, 3, C_U)
  for q in parts:
   fb.pixel(int(q[0]), int(q[1]), C_E)
   fb.pixel(int(q[0]) + 1, int(q[1]), C_F)
  if inv == 0 or frm % 6 < 3:
   s_, c_ = math.sin(sa), math.cos(sa)
   nx, ny = sx + s_ * 11, sy - c_ * 11
   lx, ly = sx + math.sin(sa + 2.5) * 9, sy - math.cos(sa + 2.5) * 9
   rx, ry = sx + math.sin(sa - 2.5) * 9, sy - math.cos(sa - 2.5) * 9
   fb.line(int(nx), int(ny), int(lx), int(ly), C_S)
   fb.line(int(nx), int(ny), int(rx), int(ry), C_S)
   fb.line(int(lx), int(ly), int(rx), int(ry), C_S)
   if thr:
    fx, fy_ = sx - s_ * (8 + frm % 3 * 3), sy + c_ * (8 + frm % 3 * 3)
    fb.line(int(sx - s_ * 6 + c_ * 3), int(sy + c_ * 6 + s_ * 3), int(fx), int(fy_), C_F)
    fb.line(int(sx - s_ * 6 - c_ * 3), int(sy + c_ * 6 - s_ * 3), int(fx), int(fy_), C_F)
  tft.blit(0, Y0, W, H, buf)
 def head():
  a.head('SC%d' % score, 'x%d' % lives)
 reset_ship()
 spawn_wave()
 draw()
 head()
 a.overlay('ASTEROIDS', 'PRESS STICK', 110, 3)
 post_reading({'st': 'ready', 'sc': 0, 'hi': 0})
 nxt = 0
 while True:
  ev = a.tick()
  if ev == 'quit':
   break
  now = time.ticks_ms()
  if ev == 'press' and state != 'play':
   score = wave = 0
   lives = 3
   bul = []
   inv = 60
   reset_ship()
   spawn_wave()
   glow((40, 20, 0))
   tft.clear(BLACK)
   head()
   state = 'play'
   post_reading({'st': 'play', 'sc': 0, 'hi': best})
   continue
  if state != 'play' or time.ticks_diff(now, nxt) < 0:
   continue
  nxt = time.ticks_add(now, 20)
  frm += 1
  ax, ay = a.axes()
  thr = 0
  mag = math.sqrt(ax * ax + ay * ay)
  if mag > 500:
   d = math.atan2(ax, -ay) - sa
   while d > 3.1416:
    d -= 6.2832
   while d < -3.1416:
    d += 6.2832
   sa += max(-0.3, min(0.3, d))
   if mag > 900 and abs(d) < 0.9:
    thr = 1
    svx += math.sin(sa) * 0.32
    svy -= math.cos(sa) * 0.32
  svx *= 0.985
  svy *= 0.985
  sx = (sx + svx) % W
  sy = (sy + svy) % H
  if ev == 'press' and len(bul) < 4:
   bul.append([sx + math.sin(sa) * 11, sy - math.cos(sa) * 11, math.sin(sa) * 7, -math.cos(sa) * 7, 36])
  for b in bul[:]:
   b[0] = (b[0] + b[2]) % W
   b[1] = (b[1] + b[3]) % H
   b[4] -= 1
   if b[4] <= 0:
    bul.remove(b)
  for r in rocks:
   r[0] = (r[0] + r[2]) % W
   r[1] = (r[1] + r[3]) % H
  for q in parts[:]:
   q[0] += q[2]
   q[1] += q[3]
   q[4] -= 1
   if q[4] <= 0:
    parts.remove(q)
  if ufo is None and frm % 600 == 599 and rocks:
   ufo = [-10.0 if rnd(2) else 250.0, float(40 + rnd(220)), 1.6, 0, [], 0]
   ufo[2] = 1.6 if ufo[0] < 0 else -1.6
  if ufo:
   ufo[0] += ufo[2]
   ufo[1] += (rnd(3) - 1) * 1.2
   ufo[5] += 1
   if ufo[5] % 70 == 0:
    dx, dy = sx - ufo[0], sy - ufo[1]
    n = math.sqrt(dx * dx + dy * dy) or 1
    ufo[4].append([ufo[0], ufo[1], dx / n * 3, dy / n * 3, 90])
   for q in ufo[4][:]:
    q[0] += q[2]
    q[1] += q[3]
    q[4] -= 1
    if q[4] <= 0 or q[0] < 0 or q[0] > W or q[1] < 0 or q[1] > H:
     ufo[4].remove(q)
   if ufo[0] < -20 or ufo[0] > 260:
    ufo = None
   else:
    for b in bul[:]:
     if abs(b[0] - ufo[0]) < 13 and abs(b[1] - ufo[1]) < 7:
      bul.remove(b)
      score += 200
      flash((50, 50, 0), 150)
      for k in range(14):
       parts.append([ufo[0], ufo[1], (rnd(21) - 10) / 4, (rnd(21) - 10) / 4, 18])
      ufo = None
      head()
      break
  for b in bul[:]:
   for r in rocks:
    dx, dy = b[0] - r[0], b[1] - r[1]
    if dx * dx + dy * dy < (RAD[r[4]] + 2) ** 2:
     rocks.remove(r)
     if b in bul:
      bul.remove(b)
     score += (0, 100, 50, 20)[r[4]]
     flash((50, 50, 50), 100)
     for k in range(8):
      parts.append([r[0], r[1], (rnd(21) - 10) / 5, (rnd(21) - 10) / 5, 14])
     if r[4] > 1:
      for k in (0, 1):
       rocks.append([r[0], r[1], (rnd(21) - 10) / 5 or 1.0, (rnd(21) - 10) / 5 or -1.0, r[4] - 1])
     head()
     break
  hitu = False
  if ufo and not inv:
   for q in ufo[4]:
    if abs(q[0] - sx) < 8 and abs(q[1] - sy) < 8:
     hitu = True
   if abs(ufo[0] - sx) < 14 and abs(ufo[1] - sy) < 10:
    hitu = True
  if inv:
   inv -= 1
  else:
   for r in rocks + ([[sx, sy, 0, 0, 1]] if hitu else []):
    dx, dy = sx - r[0], sy - r[1]
    if dx * dx + dy * dy < (RAD[r[4]] + 7) ** 2:
     for k in range(16):
      parts.append([sx, sy, (rnd(21) - 10) / 3, (rnd(21) - 10) / 3, 20])
     lives -= 1
     flash((60, 0, 0), 400)
     head()
     reset_ship()
     inv = 70
     if lives <= 0:
      state = 'over'
      best = max(best, score)
      glow((60, 0, 0))
      draw()
      a.overlay('GAME OVER', 'PRESS STICK', 110, 3)
      post_reading({'st': 'over', 'sc': score, 'hi': best})
     break
  if state != 'play':
   continue
  if not rocks:
   wave += 1
   spawn_wave()
   flash((0, 50, 0), 400)
  draw()
  a.keepalive('play', score, max(best, score))
LAND = bytes.fromhex('000000000000000000000000000000fef8070000000000000000fcffff1ffc38000f00000080ffffff0f78c0877ff00141c0ff1fff0700e0fcffff01f9ffff7ffe07f8ffffffffffffffffff7e1efcfffffffffffcffff7f3c0cfefffffffffff8fffff900c0feffffffff3f30f0ffff03e0ffffffff7f0e00f0ffff03e0ffffffff7f0600c0ffff03c0ff8fffff7f0000c0ffff00e0ff8fffff7f0000c0ff1f00e0fd9fffff27000080ff0f00e0ff9fffff3f000000ff0700e0ffffffff1d000000fe0f00f0ffffffff010000007c0e00f8ffffffff01006000f83f00f8fffffc7f01000000f07b00f8ffff78be01000000803300f8ff3f38bc0300000000fe01f8ff3f309c0300000000fc07f0ff3f20ce0300000000fc0700fc1f00ee0700000000fc3f00fc0f00fc7f01000000fc7f00fc0700f8ff07000000fc7f00f80700f0fb0d000000f83f00f83700007e10010000f83f00f83f00007f90000000e03f00f83b00c0ff19000000e01f00f81b00c0ff01000000f00f00f00100c0ff01000000f00700f00100c0ff01000000f00300700000c0f141000000f0010000000000e0e0000000f0000000000000c070000000780000000004000030000000b80100000004000000000000700000000000000000000000000000000000000000000000000100000000000000000000e0010000f0e2ff7f00000000f000c0ffffffffff3f00fcffff00f8ffffffffff3ff0ffff7fdcffffffffffff1ff0ffffffffffffffffffff1fffffffffffffffffffffffffffffffffffffffffffffffff')


def globe(a):
 global BREQ
 import math
 tft = a.tft
 W, H, Y0 = 240, 250, 36
 buf = bytearray(W * H * 2)
 fb = framebuf.FrameBuffer(buf, W, H, framebuf.RGB565)
 C_O, C_L, C_D, C_E, C_X = swap16(rgb(10, 30, 90)), swap16(rgb(70, 220, 110)), swap16(rgb(30, 130, 70)), swap16(rgb(90, 150, 255)), swap16(KY)
 C_W, C_Y, C_R = swap16(rgb(225, 235, 255)), swap16(rgb(255, 210, 40)), swap16(rgb(255, 40, 40))
 import array
 pts = array.array('f')
 for i in range(96 * 48):
  if LAND[i >> 3] >> (i & 7) & 1:
   lo = ((i % 96) + 0.5) / 96 * 6.2832 - 3.1416
   la = 1.5708 - ((i // 96) + 0.5) / 48 * 3.1416
   pts.extend((math.cos(la) * math.sin(lo), math.sin(la), math.cos(la) * math.cos(lo)))
 l0, p0 = 0.3, 0.4
 vl = vp = 0.0
 zi = 1
 ZR = (60, 85, 112, 170, 260, 400)
 def draw():
  R = ZR[zi]
  cx, cy = W // 2, H // 2
  sl, cl, sp, cp = math.sin(l0), math.cos(l0), math.sin(p0), math.cos(p0)
  fb.fill(0)
  fb.ellipse(cx, cy, R + 2, R + 2, C_E)
  fb.ellipse(cx, cy, R, R, C_O, True)
  d = 2 if R < 100 else 3
  h_ = 1
  for j in range(0, len(pts), 3):
   x = pts[j]
   y = pts[j + 1]
   z = pts[j + 2]
   z1 = x * sl + z * cl
   z2 = y * sp + z1 * cp
   if z2 > 0.02:
    x1 = x * cl - z * sl
    y2 = y * cp - z1 * sp
    px_ = int(cx + R * x1) - h_
    py_ = int(cy - R * y2) - h_
    if -d < px_ < W and -d < py_ < H:
     fb.fill_rect(px_, py_, d, d, C_L if z2 > 0.45 else C_D)
  if SP:
   for j in range(0, len(SP), 4):
    x = SP[j]
    y = SP[j + 1]
    z = SP[j + 2]
    z1 = x * sl + z * cl
    z2 = y * sp + z1 * cp
    if z2 > 0.05:
     px_ = int(cx + R * (x * cl - z * sl))
     py_ = int(cy - R * (y * cp - z1 * sp))
     if -12 < px_ < W + 12 and -12 < py_ < H + 12:
      v = SP[j + 3]
      if v < 1.5:
       fb.fill_rect(px_, py_, 2, 2, C_W)
      elif v < 2.5:
       fb.fill_rect(px_ - 1, py_ - 1, 3, 3, C_Y)
      else:
       fb.fill_rect(px_ - 2, py_ - 2, 5, 5, C_R)
       if zi > 1:
        fb.line(px_ + 2, py_ - 7, px_ - 2, py_ - 1, C_Y)
        fb.line(px_ - 2, py_ - 1, px_ + 2, py_ - 1, C_Y)
        fb.line(px_ + 2, py_ - 1, px_ - 1, py_ + 6, C_Y)
  fb.hline(cx - 8, cy, 16, C_X)
  fb.vline(cx, cy - 8, 16, C_X)
  tft.blit(0, Y0, W, H, buf)
  la = int(p0 * 57.3)
  lo = int((l0 * 57.3 + 180) % 360 - 180)
  tft.text('%2d%s %3d%s' % (abs(la), 'N' if la >= 0 else 'S', abs(lo), 'E' if lo >= 0 else 'W'), 8, 292, FG, BLACK, 2)
  tft.text(('RAIN ' + PRT + '           ')[:11], 148, 296, KY, BLACK, 1)
 tft.clear(BLACK)
 tft.text('GLOBE', 4, 8, FG, BLACK, 2)
 lastm = [-1]
 def clocks():
  if not UT:
   return
  t = UT[0] + time.ticks_diff(time.ticks_ms(), UT[1]) // 1000
  m = t // 60
  if m == lastm[0]:
   return
  lastm[0] = m
  for k, (nm, off) in enumerate((('SYD', UT[2]), ('LON', UT[3]))):
   q = (t + off * 3600) % 86400
   tft.text('%s %02d:%02d' % (nm, q // 3600, q // 60 % 60), 150, 6 + k * 14, KY, BLACK, 1)
 draw()
 post_reading({'st': 'play', 'sc': 0, 'hi': 0})
 glow((0, 20, 60))
 nxt = 0
 lastau = time.ticks_ms()
 while True:
  ev = a.tick()
  if ev == 'quit':
   break
  clocks()
  now = time.ticks_ms()
  if BREQ:
   BREQ = 0
   if zi > 0:
    zi -= 1
    draw()
  if ev == 'press':
   zi = (zi + 1) % 6
   draw()
   continue
  if time.ticks_diff(now, nxt) < 0:
   continue
  ax, ay = a.axes()
  k = (0.5 + ZR[1] / ZR[zi] * 0.5)
  tx = ax / 2000 * 0.09 / k if abs(ax) > 250 else 0.0
  ty = -ay / 2000 * 0.07 / k if abs(ay) > 250 else 0.0
  vl += (tx - vl) * 0.4
  vp += (ty - vp) * 0.4
  if abs(vl) > 0.002 or abs(vp) > 0.002:
   l0 += vl
   p0 = max(-1.45, min(1.45, p0 + vp))
   draw()
  au = time.ticks_diff(now, lastau) * 1.745e-6
  if au > 0.003:
   lastau = now
   l0 -= au
   draw()
  nxt = time.ticks_add(time.ticks_ms(), 20)
  a.keepalive('play', 0, 0)


def handle(c):
 global pend, act, hwmsg
 if c and ('pr' in c or 'ut' in c or 'in' in c or 'hd' in c):
  try:
   setpr(c)
  except Exception:
   pass
 while c:
  pend = None
  for k in SET:
   if k in c:
    SET[k] = 1 if c[k] else 0
  c.update(SET)
  try:
   if c.get('jtest'):
    t_ = Tft()
    t_.clear(BLACK)
    t_.bl(1)
    out = []
    for i in range(12):
     v = (mos.adc(JX), mos.adc(JY), Pin(JSW, Pin.IN, Pin.PULL_UP).value())
     out.append(v)
     t_.text('X %4d  ' % v[0], 8, 80, FG, BLACK, 3)
     t_.text('Y %4d  ' % v[1], 8, 130, FG, BLACK, 3)
     t_.text('SW %d  ' % v[2], 8, 180, FG, BLACK, 3)
     mos.sleep(1)
    t_.close()
    hwmsg = 'J ' + ' '.join('%d,%d,%d' % q for q in out[::3])
    post_reading()
   elif c.get('soundlab'):
    soundlab()
   elif c.get('snake'):
    snake(c)
   elif c.get('menu'):
    menu(c)
   elif c.get('pong'):
    pong(c)
   elif c.get('racer'):
    racer(c)
   elif c.get('invaders'):
    invaders(c)
   elif c.get('breakout'):
    run('breakout', (0, 40, 40), breakout, c)
   elif c.get('tetris'):
    run('tetris', (40, 0, 40), tetris, c)
   elif c.get('globe'):
    run('globe', (0, 20, 60), globe, c)
   elif c.get('asteroids'):
    run('asteroids', (40, 20, 0), asteroids, c)
  except Exception as e:
   pend = None
   hwmsg = 'x ' + repr(e)[:70]
   act = ''
   try:
    post_reading()
   except Exception:
    pass
  c = pend
 act = ''
while True:
 down, t = 0, time.ticks_ms()
 while time.ticks_diff(time.ticks_ms(), t) < 120:
  b = btn.value()
  if b == 0:
   down = 1
   if was:
    presses += 1
  was = b
  time.sleep_ms(8)
 n += 1
 mos.post(n=n, btn=down, presses=presses, temp=esp32.mcu_temperature(), rssi=mos.wlan.status('rssi'), act=act, hw=hwmsg, fx=SET['fx'], fy=SET['fy'], sw=SET['sw'], sd=SET['sd'], js=SET['js'])
 last = time.ticks_ms()
 c = mos.command()
 handle(c or {'menu': 1})
 mos.every(0.2)
