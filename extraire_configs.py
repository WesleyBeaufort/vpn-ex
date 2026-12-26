import base64, re, urllib.request

PAT = re.compile(r"(?:vless|vmess|trojan|ss|hy2|hysteria2)://\S+")
vus = {}
for url in open("sources_vpn.txt").read().split():
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        txt = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "ignore")
        if "://" not in txt:  # abonnement encodé en base64
            b = "".join(txt.split())
            txt = base64.b64decode(b + "=" * (-len(b) % 4)).decode("utf-8", "ignore")
        liens = PAT.findall(txt)
        vus.update(dict.fromkeys(liens))
        print(len(liens), url)
    except Exception as e:
        print("ECHEC", url, e)
open("configs.txt", "w", encoding="utf-8").write("\n".join(vus) + "\n")
print(len(vus), "configs uniques dans configs.txt")
