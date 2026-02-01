# RADAR Service

The REST service that serves an MJPEG stream of radar images.

Endpoint: `http://127.0.0.1:5100?zoom=5&lat=52.26522&lon=10.52525`

![example](example.png)

## Getting Started
- Install PDM: `curl -sSL https://pdm-project.org/install.sh | bash`
- Install python dependencies and environment: `pdm install`

# Commands
- Run: `pdm start`

# Autostart On Boot
- Copy service template `sudo cp radar.service /etc/systemd/system/radar.service`
- Open service configuration `sudo nano /etc/systemd/system/radar.service` and adapt paths of `ExecStart` and `WorkingDirectory`
- Reload and Enable serivce: 
  - `sudo systemctl daemon-reload`
  - `sudo systemctl enable radar.service`
  - `sudo systemctl start radar.service`

