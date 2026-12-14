# Face Shift on Render Free

The default engine uses OpenCV frontal face detection and seamless cloning. It blends a patch, not a neural identity transfer. Use front-facing shots with similar angles, lighting and scale. Only use consenting adults' photos. Results are labelled as edited.

1. Create a bot using /newbot in Telegram's verified @BotFather. Keep the token private. Stop any older polling copy of this bot.
2. Open https://dashboard.render.com/ and select New → Blueprint. Choose the F-swap-2.0- repository, main branch and render.yaml at the root.
3. Check the service shows Free. Enter TELEGRAM_BOT_TOKEN directly in Render when prompted. The Blueprint generates TELEGRAM_WEBHOOK_SECRET. Never commit either value.
4. Apply the Blueprint. Alternatively choose New → Web Service, Python 3, Free, build command pip install -r requirements.txt and start command python main.py. For manual setup also generate a 32-character alphanumeric TELEGRAM_WEBHOOK_SECRET. Set health check path /healthz.
5. Render supplies PORT and RENDER_EXTERNAL_URL. Startup registers the HTTPS /telegram webhook. Wait for Live, then open /healthz on the service URL. Expect {"status":"ok"}. This checks startup, not photo quality.
6. In a private chat send /start then /swap. Send one photo, wait for the prompt, then send the target separately. Try /cancel between photos. Save the result before the 60-second deletion attempt.

Free services sleep after 15 idle minutes and may take a minute to wake. Sessions and deletion timers can be lost on restart. Pending sources expire after 10 minutes. The bot tries to delete input photo messages after download. Telegram and hosting providers may keep data. No database or image files are created by the bot. Any Telegram user who finds the bot can use it privately.

The original InsightFace path is optional and untested here. Leave MODEL_PATH unset on Free. It requires a separate environment with compatible InsightFace, ONNX Runtime, buffalo_l and a licensed local inswapper model. These are excluded from the free build.

References: https://render.com/docs/free and https://render.com/docs/blueprint-spec
