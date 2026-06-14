# Garden of Eden

A desktop and mobile controller for the [Gardyn Studio](https://mygardyn.com) hydroponic system, built on top of the [garden-of-eden](https://github.com/iot-root/garden-of-eden) Flask API.

Control your lights, pump, and camera. Set schedules that run autonomously on the Pi even when the app is closed. Record week-long timelapses of your plants growing.

![Garden of Eden App](https://raw.githubusercontent.com/iot-root/garden-of-eden/main/docs/gardyn.jpg)

## Features

- Live sensor readings — temperature, water level, PCB temp
- Manual light and pump controls with brightness/speed sliders
- Cron-based scheduling (runs on the Pi, survives PC shutdown)
- Camera preview with expandable modal
- Long-interval timelapse recording (5 min → 2 hrs per frame)
- Works as a desktop app (Electron) or in any browser via Tailscale

## Requirements

**Hardware**
- Gardyn Studio with Raspberry Pi Zero W inside
- USB webcam connected to the Pi (for camera features)

**Pi software**
- [garden-of-eden](https://github.com/iot-root/garden-of-eden) Flask API
- `fswebcam` — `sudo apt install fswebcam`
- `ffmpeg` — `sudo apt install ffmpeg`
- `tailscale` — for remote access (optional)

**Desktop**
- Node.js + npm

## Pi Setup

1. Clone and set up [garden-of-eden](https://github.com/iot-root/garden-of-eden) on your Pi
2. Replace its `run.py` with the one in the `pi/` folder of this repo
3. Set an API password in your systemd service:
   ```
   Environment=GARDEN_API_KEY=yourpasswordhere
   ```
4. Reload and restart:
   ```bash
   sudo systemctl daemon-reload && sudo systemctl restart garden-api
   ```

## Desktop App Setup

```bash
npm install
npm start
```

On first launch, a setup wizard will ask for your Pi's local IP and (optionally) a Tailscale IP for remote access.

## Phone / Remote Access

Install [Tailscale](https://tailscale.com) on both the Pi and your phone. Enter the Pi's Tailscale IP (`100.x.x.x`) in the setup wizard. The app works from anywhere with Tailscale running.

## Water Level Calibration

The water level sensor reads distance in cm from the top of the tank to the water surface. Default thresholds assume a ~20cm deep tank. To calibrate:

1. Fill the tank completely, note the cm reading
2. Update `FULL_CM` in `index.html`
3. When the tank runs low, note that reading and update `EMPTY_CM`

## License

MIT
