# Shared by both entry points, including shells without login startup files.
export PATH="$PATH:/Library/Frameworks/Python.framework/Versions/Current/bin:/opt/homebrew/bin:/usr/local/bin"
if [[ "$(uname -s)" == Darwin && -x /Library/Frameworks/Python.framework/Versions/Current/bin/python3 ]]; then
  export PATH="/Library/Frameworks/Python.framework/Versions/Current/bin:$PATH"
fi
export GIT_TERMINAL_PROMPT=0 GIT_ASKPASS=/usr/bin/false SSH_ASKPASS_REQUIRE=never
export GIT_SSH_COMMAND='ssh -o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=20'
export GH_PROMPT_DISABLED=1 GH_PAGER=cat AWS_PAGER='' AWS_CLI_AUTO_PROMPT=off PIP_NO_INPUT=1
export PYTHONUNBUFFERED=1
exec </dev/null
# Counts only, scoped to this shell's two-command chain. Never an approval.
export EOL_COUNTS="$ROOT/_local/order-summary-$PPID"
