#!/bin/sh
set -eu
hook="$(dirname "$0")/personal-hooks/pre-push"
tmp=$(mktemp -d)
trap 'rm -f "$tmp/ssh"; rmdir "$tmp"' EXIT
printf '%s\n' '#!/bin/sh' 'echo "Hi $TEST_LOGIN! authenticated" >&2' 'exit 1' > "$tmp/ssh"
chmod +x "$tmp/ssh"
export PATH="$tmp:$PATH" TEST_LOGIN=mbabeker5
"$hook" origin git@github.com:mbabeker5/demo.git
"$hook" origin ssh://git@github.com/mbabeker5/demo.git
"$hook" origin /tmp/local
for url in https://github.com/MoBabeker/demo git@github.com:MoBabeker/demo.git git@github.com:mbabeker5/../MoBabeker/demo.git https://github.com/mbabeker5/demo; do
  if "$hook" origin "$url" 2>/dev/null; then exit 1; fi
done
if TEST_LOGIN=MoBabeker "$hook" origin git@github.com:mbabeker5/demo.git 2>/dev/null; then exit 1; fi
echo '8 push checks passed'
