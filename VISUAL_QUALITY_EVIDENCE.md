
## Automated OpenVINO visual evidence

The OpenVINO visual quality workflow runs on a self-hosted Windows runner, using the
local Intel CPU/GPU and model cache. It generates three different subjects at each
requested inference step (default 4, 8, 12), then uploads the PNGs, contact sheet,
metrics.json and report.html as a GitHub Actions artifact.

### One-time runner setup

1. Open this repository on GitHub and go to Settings → Actions → Runners → New self-hosted runner.
2. Choose Windows x64 and follow GitHub's displayed commands exactly. Never share the runner registration token.
3. Keep the default labels self-hosted, windows and x64.
4. Run the runner under the same Windows account that can access the local model cache.
5. Keep the runner online while the workflow executes. Start it from Actions → OpenVINO visual quality evidence → Run workflow.

The workflow first checks %USERPROFILE%\Documents\spec_engine_files_publish\models\huggingface.
Edit .github/workflows/visual-quality.yml if the model cache is stored elsewhere.

### Review loop

Download the openvino-visual-quality artifact from the completed workflow run.
Open contact_sheet.jpg for the comparison and inspect each PNG for subject accuracy,
composition, detail, anatomy, lighting and prompt responsiveness. metrics.json detects
obvious flat/corrupt outputs but does not claim RGB statistics prove artistic quality.
A generation failure or suspiciously flat output fails the job.

The self-hosted runner must be online. Model weights are not committed to Git.
