# app.py — what this board does. Change it, push it, and the board is running it
# in about 2 s (a soft restart). `mos` is the board; mos.py lists everything on it.
#
#   mos.post(**fields)   add a reading to this board's feed (~0.2 s: blocks for one HTTPS round trip)
#   mos.every(s)         wait out the rest of an s-second loop — pace loops with this
#   mos.sleep(s)         wait s seconds
#       while waiting, the runtime acts on commands (LED), picks up new code, and
#       keeps the status fresh — so a loop must wait with one of these two
#   mos.command()        a command sent since boot, once, or None — for your own commands
#   mos.adc(pin)         raw 0–4095 on an ADC1 pin (S3: GPIO 1–10)
#   mos.dht(pin)         (tempC, rh) from a DHT22, or (None, None)
#   mos.led.hold(mode)   take the LED: 'on' 'off' 'slow' 'fast', optional (r, g, b)
#   mos.led.release()    give the LED back to the status display
#   mos.pins             wiring the operator put in this board's config, often {}
#   mos.wlan             the board's Wi-Fi interface
#
# The default program: every 10 s, post one reading with each sensor listed in
# WIRED. With nothing wired the reading is just the runtime's up, boot and ack —
# a heartbeat. Wire a sensor, add it to WIRED, push.
#
#   <name>   each sensor in WIRED, under its name: raw 0–4095 for an analog pin;
#            tempC and rh for a DHT22 (None when it doesn't answer)

EVERY = 10                  # seconds between readings

# What is wired: name -> GPIO. Analog sensors on ADC1 (S3: GPIO 1–10); a name
# starting with "dht" reads a DHT22. Leave out anything not wired: an unconnected
# analog pin still reads numbers, and they are noise.
#   WIRED = {'light': 4, 'soil': 3, 'dht': 5}
WIRED = {}


def sensors():
    out = {}
    for name, pin in WIRED.items():
        if name.startswith('dht'):
            out['tempC'], out['rh'] = mos.dht(pin)
        else:
            out[name] = mos.adc(pin)
    return out


while True:
    mos.post(**sensors())
    mos.every(EVERY)
