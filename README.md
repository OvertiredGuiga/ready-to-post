# Ready to Post

[Leia em português (Brasil)](README.pt-BR.md)

Check a video locally before posting to **TikTok**, **Instagram Reels**, or **YouTube Shorts**. Drop one file into the app to see its technical properties and what each platform check means. Ready to Post does not need an account, upload your video, or modify the original file.

## Preview

![Ready to Post in English displaying results for a synthetic video](docs/preview.png)

## Run on Linux Mint

Extract the ZIP (or open your checkout), then run these commands **from the folder containing `requirements.txt`**:

```bash
sudo apt install ffmpeg python3-venv
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m tanoformato.app
```

Use **Python 3.10 or newer**. Installing dependencies needs an internet connection; analyzing videos does not. On later runs, use only the last command. To open a specific file when launching, add its path after the module name, for example:

```bash
.venv/bin/python -m tanoformato.app "exemplos/exemplo-vertical-45s.mp4"
```

The app opens in English by default. Select **Português (Brasil)** in the language dropdown if you prefer. If FFmpeg is not detected, check that both `ffprobe -version` and `ffmpeg -version` work in your terminal.

## Read the results

- **File:** duration, resolution, aspect ratio, FPS, codecs, and whether an audio track exists. An audio track can be silent; its presence says nothing about whether you have rights to use it.
- **Decode test:** optional check that FFmpeg can read the selected audio and video streams to the end. This can take longer on large files. It does not judge picture quality, editing, lip sync, or how a platform will process the upload.
- **TikTok:** the card checks the **Creator Rewards** duration criterion, not whether the file can be posted. Official TikTok pages use different wording about **exactly 60 seconds**, so the app shows a warning at that boundary.
- **Instagram Reels:** **9:16** is a recommendation. Videos over **3 minutes** receive a discovery warning, not a posting or monetization failure. Publishing through the API has separate specifications.
- **YouTube Shorts:** square or vertical video up to **3 minutes** meets the basic format check for new Shorts. For videos over one minute, the app explains the effect of an active **Content ID** claim; it cannot detect one. **MP4/H.264** is recommended, not required for every upload.

**Passing these checks does not approve monetization.** The platform decides based on its current rules, your account and program status, the content and rights, and any review or claims. Confirm in the platform dashboard.

### Platform sources

Checked **2026-12-18**. Platform rules may change.

- TikTok: [Creator Rewards help](https://support.tiktok.com/en/business-and-creator/creator-rewards-program/how-is-the-creator-rewards-program-different-from-the-tiktok-creator-fund) and [duration language in the former Creator Fund FAQ](https://support.tiktok.com/en/business-and-creator/tiktok-creator-fund-us/who-is-eligible-us).
- Instagram: [Reels best practices](https://www.facebook.com/business/learn/lessons/create-fb-ig-reels), [duration and recommendations](https://srt.facebook.com/help/instagram/2720958398006062), [API publishing specifications](https://developers.facebook.com/documentation/instagram-platform/instagram-graph-api/reference/ig-user/media#reels-specs), and [Gifts and the Professional Dashboard](https://about.fb.com/news/2023/02/earn-money-on-instagram-with-gifts/).
- YouTube: [Three-minute Shorts](https://support.google.com/youtube/answer/15424877?hl=en), [Shorts monetization](https://support.google.com/youtube/answer/12504220?hl=en), and [recommended encoding settings](https://support.google.com/youtube/answer/1722171?hl=en).

## Try the sample

Open the included synthetic clip, [`exemplos/exemplo-vertical-45s.mp4`](exemplos/exemplo-vertical-45s.mp4). It should show **45 seconds**, **9:16**, and an audio track. The clip meets the Shorts format check but is too short for Creator Rewards. It should decode to the end. This tests the local workflow, not a real upload.

## Contributing

See [Contributing](CONTRIBUTING.md) for bug reports, setup, and test instructions.

## License

Ready to Post source code is under the [MIT License](LICENSE). Qt for Python and FFmpeg are separate dependencies under their own licenses.
