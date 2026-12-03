set -euo pipefail
asset=$1
type=$2
size=$(stat -c%s "$asset")
test "$size" -lt 2147483648
curl -fsS --retry 2 -H "Authorization: Bearer $GH_TOKEN" "https://api.github.com/repos/$GITHUB_REPOSITORY/releases/$RELEASE_ID" -o release.json
existing=$(python3 - "$asset" <<'PY'
import hashlib,json,os,sys
from pathlib import Path
p=Path(sys.argv[1])
r=json.load(open('release.json'))
assert r['draft'] and any(x['id']==int(os.environ['SOURCE_ID']) for x in r['assets'])
found=next((x for x in r['assets'] if x['name']==p.name),None)
if found:
    with p.open('rb') as f: digest='sha256:'+hashlib.file_digest(f,'sha256').hexdigest()
    assert found['state']=='uploaded' and found['size']==p.stat().st_size and found['digest']==digest
print('yes' if found else 'no')
PY
)
if [ "$existing" = yes ]; then exit 0; fi
curl --fail-with-body --silent --show-error -H "Authorization: Bearer $GH_TOKEN" -H "Content-Type: $type" -X POST --upload-file "$asset" "https://uploads.github.com/repos/$GITHUB_REPOSITORY/releases/$RELEASE_ID/assets?name=$asset" -o uploaded.json
python3 - "$asset" <<'PY'
import hashlib,json,sys
from pathlib import Path
p=Path(sys.argv[1])
with p.open('rb') as f: digest='sha256:'+hashlib.file_digest(f,'sha256').hexdigest()
a=json.load(open('uploaded.json'))
assert (a['name'],a['state'],a['size'],a['digest'])==(p.name,'uploaded',p.stat().st_size,digest)
print(a['browser_download_url'],a['size'],a['digest'])
PY
