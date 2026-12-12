#!/bin/zsh
# Double-click to start ExportGuard. The key is only kept in this window and is never saved.
cd "${0:A:h}" || exit 1
pkill -f "streamlit run app.py" && sleep 1   # close older copies, which may show old code

while read -rsk 1 -t 0.3 ignored; do :; done   # drop anything typed before the question appeared
echo
echo "Paste your Anthropic key and press Enter. Nothing will appear as you paste."
echo "To run without AI, type demo and press Enter."
key=""
while [[ -z "$key" ]]; do
  read -rs "key?Key: " || exit 1
  echo
  [[ -z "$key" ]] && echo "Nothing was entered. Paste the key, or type demo."
done
if [[ "$key" == "demo" ]]; then unset ANTHROPIC_API_KEY; else export ANTHROPIC_API_KEY="$key"; fi
unset key
.venv/bin/python -m streamlit run app.py
