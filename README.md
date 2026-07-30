# local internet speed test

A simple desktop app for checking your internet connection. It measures ping, download speed, and upload speed from your computer. So you no longer have to go online in order to check your speed.

## What it does

- Runs a ping test and shows minimum, average, maximum, and jitter values.
- Measures download and upload speed with a small background test.
- Shows the results in a simple window with a live gauge and a few summary values.
- Lets you switch between KB/s, MB/s, and GB/s.

## Install from a release

If you want the easiest setup, download the latest release from the GitHub Releases page for this repository and run the executable for your system.

## Install from source

Requirements:

- Python 3.10+
- `customtkinter`

Install the Python packages:

```bash
pip install -r requirements.txt
```

Run the app:

```bash
python main.py
```

## How it works

1. The app connects to a public test endpoint and measures ping.
2. It downloads a small amount of data to estimate download speed.
3. It uploads a small payload to estimate upload speed.
4. The results are shown in the window so you can compare them quickly.

## Project files

- `main.py` – the user interface
- `speedtest_backend.py` – the test logic and network calls
- `main.spec` – PyInstaller packaging config

## Notes

Results can vary depending on your internet connection, the time of day, and the public test service being used.
Usage on copilot: i used it to push to github and write part of the readme file
