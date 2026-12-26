#!/usr/bin/env python3
"""Sites de serveurs VPN (VPN Gate et équivalents) : OpenVPN, SSTP, L2TP, SoftEther + sites de clés/nœuds.

Chaque extracteur renvoie des liens uniformes ; les fichiers .ovpn complets sont mis de côté
dans OVPN_FILES (lien -> contenu) puis enregistrés en base par le moteur."""
import base64
import html as _html
import io
import json
import re
import threading
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor

import channel_discovery

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36",
      "Accept-Language": "en-US,en;q=0.9"}
OVPN_FILES = {}
HANDLES = set()     # canaux Telegram cités dans les dépôts lus
_LOCK = threading.Lock()
_REPO_SLOTS = threading.Semaphore(6)    # archives zip en mémoire : pas plus de 6 à la fois
_SITE_SLOTS = threading.Semaphore(24)

URI = re.compile(r"(?<![a-z])(?:vless|vmess|trojan|ssr?|hy2|hysteria2|tuic|wireguard|anytls|sstp)://[A-Za-z0-9\-._~:/?#\[\]@!$&'()*+,;=%|]{12,}")
SUBFILE = re.compile(r"https?://[^\s\"'<>\\()]+?\.(?:txt|ya?ml)(?![A-Za-z])")
B64_BIG = re.compile(r"[A-Za-z0-9+/]{1500,}={0,2}")
IP_RE = r"(?:\d{1,3}\.){3}\d{1,3}"

# (nom, url, type) — chaque entrée a été testée en vrai avant d'être ajoutée
SITES = [
    ("VPN Gate (API officielle)", "https://www.vpngate.net/api/iphone/", "vpn_list"),
    ("VPN Gate (liste SSTP/L2TP/SoftEther)", "https://www.vpngate.net/en/", "vpn_list"),
    ("VPN Gate Japon (miroir)", "https://download.vpngate.jp/cn/", "vpn_list"),
    ("VPNHub (serveurs SoftEther/SSTP/L2TP)", "https://www.vpnhub.me/en/all-ssl-vpn.html?page={1-100}", "vpn_pages"),
    ("VPNHub (SSTP)", "https://www.vpnhub.me/en/all-sstp-vpn.html?page={1-100}", "vpn_pages"),
    ("VPNHub (L2TP)", "https://www.vpnhub.me/en/all-l2tp-vpn.html?page={1-53}", "vpn_pages"),
    ("VPN Gate List Mirror", "https://raw.githubusercontent.com/GeorgeXie2333/vpngate-list-mirror/main/data/servers.json", "vpn_list"),
    ("VPN Gate List Mirror 2", "https://raw.githubusercontent.com/zzusec/vpngate-list-mirror/main/data/servers.json", "vpn_list"),
    ("Dépôt sinspired/VpngateAPI", "https://github.com/sinspired/VpngateAPI", "vpn_repo"),
    ("Dépôt fdciabdul/Vpngate-Scraper-API", "https://github.com/fdciabdul/Vpngate-Scraper-API", "vpn_repo"),
    ("Dépôt 9xN/auto-ovpn", "https://github.com/9xN/auto-ovpn", "vpn_repo"),
    ("Dépôt AbolDev/vpngate-mirror", "https://github.com/AbolDev/vpngate-mirror", "vpn_repo"),
    ("Dépôt kanpianer/.ovpn-vault", "https://github.com/kanpianer/.ovpn-vault", "vpn_repo"),
    ("Dépôt luckylukam/vpngate_servers", "https://github.com/luckylukam/vpngate_servers", "vpn_repo"),
    ("Dépôt thihabobo/vpngate-cache", "https://github.com/thihabobo/vpngate-cache", "vpn_repo"),
    ("Dépôt F0rc3Run/F0rc3Run", "https://github.com/F0rc3Run/F0rc3Run", "vpn_repo"),
    ("Dépôt Hatefsh/Free-config", "https://github.com/Hatefsh/Free-config", "vpn_repo"),
    ("Site outlinekeys.com", "https://outlinekeys.com/", "vpn_site"),
    ("Site outlinekeys.com/protocols/vless", "https://outlinekeys.com/protocols/vless/", "vpn_site"),
    ("Site v2nodes.com", "https://www.v2nodes.com/", "vpn_site"),
    ("Site vlesska.com/vless", "https://vlesska.com/vless", "vpn_site"),
    ("Site clashnode.github.io", "https://clashnode.github.io/", "vpn_site"),
    ("Site oneclash.cc", "https://oneclash.cc/", "vpn_site"),
    ("Site free.datiya.com", "https://free.datiya.com/", "vpn_site"),
    ("Site clash-meta.github.io", "https://clash-meta.github.io/", "vpn_site"),
    ("Site nodev2ray.com", "https://nodev2ray.com/", "vpn_site"),
    ("Site shareclash.github.io", "https://shareclash.github.io/", "vpn_site"),
    ("Site clashgithub.com", "https://clashgithub.com/", "vpn_site"),
    ("Site wanzhuanmi.com", "https://wanzhuanmi.com/", "vpn_site"),
    ("Site v2rayc.github.io", "https://v2rayc.github.io/", "vpn_site"),
    ("Site freev2raynode.com", "https://www.freev2raynode.com/", "vpn_site"),
    ("Site clashfree.net", "https://clashfree.net/", "vpn_site"),
    ("Site free-clash-v2ray.github.io", "https://free-clash-v2ray.github.io/", "vpn_site"),
    ("Site tglaoshiji.github.io/nodeshare", "https://tglaoshiji.github.io/nodeshare/", "vpn_site"),
    ("Site stairnode.com", "https://stairnode.com/", "vpn_site"),
    ("Site ssrshare.xyz", "https://ssrshare.xyz/", "vpn_site"),
    ("Site freeclashnode.com", "https://www.freeclashnode.com/", "vpn_site"),
    ("Site nodefree.me", "https://nodefree.me/", "vpn_site"),
    ("Site mibei77.com", "https://www.mibei77.com/", "vpn_site"),
    ("Site v2rayshare.org", "https://v2rayshare.org/", "vpn_site"),
    ("Site freevpnkeys.com", "https://freevpnkeys.com/", "vpn_site"),
    ("Site clashfreenode.com", "https://clashfreenode.com/", "vpn_site"),
    ("Site v2raynode.github.io", "https://v2raynode.github.io/", "vpn_site"),
    ("Site clash-v2ray.github.io", "https://clash-v2ray.github.io/", "vpn_site"),
    ("Site clashgithub.github.io", "https://clashgithub.github.io/", "vpn_site"),
    ("Site v2rayng.org", "https://v2rayng.org/", "vpn_site"),
    ("Site nodeclash.github.io", "https://nodeclash.github.io/", "vpn_site"),
    ("Site freenode-clash.github.io", "https://freenode-clash.github.io/", "vpn_site"),
    ("Site v2ray-node.github.io", "https://v2ray-node.github.io/", "vpn_site"),
    ("Site clash-nodes.github.io", "https://clash-nodes.github.io/", "vpn_site"),
    ("Site vless.how", "https://vless.how/", "vpn_site"),
    ("Site vless.ink", "https://vless.ink/", "vpn_site"),
    ("Site nichec.com", "https://nichec.com/", "vpn_site"),
    ("Site blog.banyunxiaoxi.icu", "https://blog.banyunxiaoxi.icu/", "vpn_site"),
    ("Site nodes.banyunxiaoxi.icu", "https://nodes.banyunxiaoxi.icu/", "vpn_site"),
    ("Site v2rayn.org", "https://v2rayn.org/", "vpn_site"),
    ("Site blog.bgcbuilding.com/freeharbor", "https://blog.bgcbuilding.com/freeharbor/", "vpn_site"),
    ("Site v2cross.com", "https://v2cross.com", "vpn_site"),
    ("Site jiedianleida.com", "https://jiedianleida.com/", "vpn_site"),
    ("Site haiwanai.com/free-node", "https://haiwanai.com/free-node/", "vpn_site"),
    ("Site proxygo.org/freenode", "https://proxygo.org/freenode/", "vpn_site"),
    ("Site nodes.zhuhai.uk", "https://nodes.zhuhai.uk/", "vpn_site"),
    ("Site slightripple.com", "https://slightripple.com", "vpn_site"),
    ("Site jiedianshouce.com", "https://jiedianshouce.com/", "vpn_site"),
    ("Site nodesradar.com", "https://nodesradar.com/", "vpn_site"),
    ("Site my-vpn.click", "https://my-vpn.click", "vpn_site"),
    ("Site freekeys.org", "https://freekeys.org", "vpn_site"),
    ("Site vless.svinakraft.workers.dev", "https://vless.svinakraft.workers.dev", "vpn_site"),
    ("Site zhuhaiuk.github.io/free-nodes", "https://zhuhaiuk.github.io/free-nodes/", "vpn_site"),
    ("Site clashsubs.com/clash-node-subscribes-share", "https://clashsubs.com/clash-node-subscribes-share/", "vpn_site"),
    ("Site nodecats.com/free-node", "https://nodecats.com/free-node/", "vpn_site"),
    ("Site jiediangou.com/free-node", "https://jiediangou.com/free-node/", "vpn_site"),
    ("Site vpnkeys.cc/protocol/vless", "https://vpnkeys.cc/protocol/vless", "vpn_site"),
    ("Site clashstash.github.io", "https://clashstash.github.io/", "vpn_site"),
    ("Site v2raynodes.github.io", "https://v2raynodes.github.io/", "vpn_site"),
    ("Site v2rayclashnode.github.io", "https://v2rayclashnode.github.io/", "vpn_site"),
    ("Site jiedianfenxiang.github.io", "https://jiedianfenxiang.github.io/", "vpn_site"),
    ("Site vpnkeys.cc", "https://vpnkeys.cc/", "vpn_site"),
    ("Dépôt igareck/vpn-configs-for-russia", "https://github.com/igareck/vpn-configs-for-russia", "vpn_repo"),
    ("Dépôt barry-far/V2ray-Config", "https://github.com/barry-far/V2ray-Config", "vpn_repo"),
    ("Dépôt 0xRadikal/Free-v2ray-Configs", "https://github.com/0xRadikal/Free-v2ray-Configs", "vpn_repo"),
    ("Dépôt MatinGhanbari/v2ray-configs", "https://github.com/MatinGhanbari/v2ray-configs", "vpn_repo"),
    ("Dépôt kort0881/vpn-vless-configs-russia", "https://github.com/kort0881/vpn-vless-configs-russia", "vpn_repo"),
    ("Dépôt SoliSpirit/v2ray-configs", "https://github.com/SoliSpirit/v2ray-configs", "vpn_repo"),
    ("Dépôt ALIILAPRO/v2rayNG-Config", "https://github.com/ALIILAPRO/v2rayNG-Config", "vpn_repo"),
    ("Dépôt WLget/V2Ray_configs_64", "https://github.com/WLget/V2Ray_configs_64", "vpn_repo"),
    ("Dépôt nikita29a/FreeProxyList", "https://github.com/nikita29a/FreeProxyList", "vpn_repo"),
    ("Dépôt Argh94/Proxy-List", "https://github.com/Argh94/Proxy-List", "vpn_repo"),
    ("Dépôt DukeMehdi/FreeList-V2ray-Configs", "https://github.com/DukeMehdi/FreeList-V2ray-Configs", "vpn_repo"),
    ("Dépôt nyeinkokoaung404/V2ray-Configs", "https://github.com/nyeinkokoaung404/V2ray-Configs", "vpn_repo"),
    ("Dépôt V2RayRoot/V2RayConfig", "https://github.com/V2RayRoot/V2RayConfig", "vpn_repo"),
    ("Dépôt liketolivefree/kobabi", "https://github.com/liketolivefree/kobabi", "vpn_repo"),
    ("Dépôt Danialsamadi/v2go", "https://github.com/Danialsamadi/v2go", "vpn_repo"),
    ("Dépôt Firmfox/Proxify", "https://github.com/Firmfox/Proxify", "vpn_repo"),
    ("Dépôt MahanKenway/Freedom-V2Ray", "https://github.com/MahanKenway/Freedom-V2Ray", "vpn_repo"),
    ("Dépôt aviamastersgh/vpn-free-russia", "https://github.com/aviamastersgh/vpn-free-russia", "vpn_repo"),
    ("Dépôt mohamadfg-dev/telegram-v2ray-configs-collector", "https://github.com/mohamadfg-dev/telegram-v2ray-configs-collector", "vpn_repo"),
    ("Dépôt MohammadBahemmat/V2ray-Collector", "https://github.com/MohammadBahemmat/V2ray-Collector", "vpn_repo"),
    ("Dépôt lm705/vair", "https://github.com/lm705/vair", "vpn_repo"),
    ("Dépôt pog7x/vpn-configs", "https://github.com/pog7x/vpn-configs", "vpn_repo"),
    ("Dépôt pornnewbee/free-vless-VPN", "https://github.com/pornnewbee/free-vless-VPN", "vpn_repo"),
    ("Dépôt Shayanthn/V2ray-Tester-Pro", "https://github.com/Shayanthn/V2ray-Tester-Pro", "vpn_repo"),
    ("Dépôt Maskkost93/kizyak-vpn-4.0", "https://github.com/Maskkost93/kizyak-vpn-4.0", "vpn_repo"),
    ("Dépôt SoliSpirit/SolVPN", "https://github.com/SoliSpirit/SolVPN", "vpn_repo"),
    ("Dépôt asgharkapk/Sub-Config-Extractor", "https://github.com/asgharkapk/Sub-Config-Extractor", "vpn_repo"),
    ("Dépôt Mehinator/Derafsh", "https://github.com/Mehinator/Derafsh", "vpn_repo"),
    ("Dépôt R3ZARAHIMI/tg-v2ray-configs-every2h", "https://github.com/R3ZARAHIMI/tg-v2ray-configs-every2h", "vpn_repo"),
    ("Dépôt miladtahanian/Config-Collector", "https://github.com/miladtahanian/Config-Collector", "vpn_repo"),
    ("Dépôt Alirewa/V2ray-Configs", "https://github.com/Alirewa/V2ray-Configs", "vpn_repo"),
    ("Dépôt kasesm/Free-Config", "https://github.com/kasesm/Free-Config", "vpn_repo"),
    ("Dépôt wlunlocker/vpn-configs", "https://github.com/wlunlocker/vpn-configs", "vpn_repo"),
    ("Dépôt looomix/Node-Configs", "https://github.com/looomix/Node-Configs", "vpn_repo"),
    ("Dépôt splatedk-web/vless-splate-configs-country", "https://github.com/splatedk-web/vless-splate-configs-country", "vpn_repo"),
    ("Dépôt Mokafela/Config-Finder", "https://github.com/Mokafela/Config-Finder", "vpn_repo"),
    ("Dépôt Idolvpn/Automate-V2ray-Config-Collector", "https://github.com/Idolvpn/Automate-V2ray-Config-Collector", "vpn_repo"),
    ("Dépôt mohammadaz2/v2rayConfigsForYou", "https://github.com/mohammadaz2/v2rayConfigsForYou", "vpn_repo"),
    ("Dépôt ProblemTheCode/SylphNet-public", "https://github.com/ProblemTheCode/SylphNet-public", "vpn_repo"),
    ("Dépôt YawStar/Proxy-Hunter", "https://github.com/YawStar/Proxy-Hunter", "vpn_repo"),
    ("Dépôt AmazingCoderA/PypsCFG", "https://github.com/AmazingCoderA/PypsCFG", "vpn_repo"),
    ("Dépôt Andrejewild/hiddify-singbox-configs-ru", "https://github.com/Andrejewild/hiddify-singbox-configs-ru", "vpn_repo"),
    ("Dépôt freeVpnMan/abc-configs-free-vpn-proxy", "https://github.com/freeVpnMan/abc-configs-free-vpn-proxy", "vpn_repo"),
    ("Dépôt mehrtat/vless-collector", "https://github.com/mehrtat/vless-collector", "vpn_repo"),
    ("Dépôt qubertuwu/whitelist", "https://github.com/qubertuwu/whitelist", "vpn_repo"),
    ("Dépôt CAA-Family/CAA_V2ray", "https://github.com/CAA-Family/CAA_V2ray", "vpn_repo"),
    ("Dépôt KillerKingSolo/RealityHop", "https://github.com/KillerKingSolo/RealityHop", "vpn_repo"),
    ("Dépôt amirkma/proxykma", "https://github.com/amirkma/proxykma", "vpn_repo"),
    ("Dépôt Andrejewild/happ-v2rayng-configs", "https://github.com/Andrejewild/happ-v2rayng-configs", "vpn_repo"),
    ("Dépôt TheCrowCreature/v2rayExtractor", "https://github.com/TheCrowCreature/v2rayExtractor", "vpn_repo"),
    ("Dépôt Badgertronics/vpngate-client", "https://github.com/Badgertronics/vpngate-client", "vpn_repo"),
    ("Dépôt VPNLK-online/VPNLK.online", "https://github.com/VPNLK-online/VPNLK.online", "vpn_repo"),
    ("Dépôt mahdyaralipor/v2all", "https://github.com/mahdyaralipor/v2all", "vpn_repo"),
    ("Dépôt kort0881/vpn-aggregator", "https://github.com/kort0881/vpn-aggregator", "vpn_repo"),
    ("Dépôt 3000S-HTTP/sNSub", "https://github.com/3000S-HTTP/sNSub", "vpn_repo"),
    ("Dépôt mirrorrepomagic/free-v2ray-public-list", "https://github.com/mirrorrepomagic/free-v2ray-public-list", "vpn_repo"),
    ("Dépôt Z-ikko/ZikkO-Vpn-configs", "https://github.com/Z-ikko/ZikkO-Vpn-configs", "vpn_repo"),
    ("Dépôt noahclanman/free-xray-gcp", "https://github.com/noahclanman/free-xray-gcp", "vpn_repo"),
    ("Dépôt janeblower/ours", "https://github.com/janeblower/ours", "vpn_repo"),
    ("Dépôt imnocrew/vpn-configs", "https://github.com/imnocrew/vpn-configs", "vpn_repo"),
    ("Dépôt rzashakeri/v2ray-configs", "https://github.com/rzashakeri/v2ray-configs", "vpn_repo"),
    ("Dépôt NamiraNet/V2Configs", "https://github.com/NamiraNet/V2Configs", "vpn_repo"),
    ("Dépôt miraali1372/mirsub", "https://github.com/miraali1372/mirsub", "vpn_repo"),
    ("Dépôt slxkware/Vless-list", "https://github.com/slxkware/Vless-list", "vpn_repo"),
    ("Dépôt kringemega/VlessParser", "https://github.com/kringemega/VlessParser", "vpn_repo"),
    ("Dépôt Kurdeus/V2ray-Workflow", "https://github.com/Kurdeus/V2ray-Workflow", "vpn_repo"),
    ("Dépôt q31r/Qode-free-v2ray-proxy", "https://github.com/q31r/Qode-free-v2ray-proxy", "vpn_repo"),
    ("Dépôt LeistDev/ONE-VPN", "https://github.com/LeistDev/ONE-VPN", "vpn_repo"),
    ("Dépôt ramram33/Ram-v2ray-configs", "https://github.com/ramram33/Ram-v2ray-configs", "vpn_repo"),
    ("Dépôt jackrun123/v2ray_configs", "https://github.com/jackrun123/v2ray_configs", "vpn_repo"),
    ("Dépôt ssbaxys/v2ray-configs", "https://github.com/ssbaxys/v2ray-configs", "vpn_repo"),
    ("Dépôt gbcwror/v2ray-tester", "https://github.com/gbcwror/v2ray-tester", "vpn_repo"),
    ("Dépôt qiuqiu886/vpngate-sstp", "https://github.com/qiuqiu886/vpngate-sstp", "vpn_repo"),
    ("Dépôt Hinderchik/free-vless", "https://github.com/Hinderchik/free-vless", "vpn_repo"),
    ("Dépôt pashadolf/Eternal-Sub", "https://github.com/pashadolf/Eternal-Sub", "vpn_repo"),
    ("Dépôt AmirVoid12/Free-Configs", "https://github.com/AmirVoid12/Free-Configs", "vpn_repo"),
    ("Dépôt komoterdon/free-sub", "https://github.com/komoterdon/free-sub", "vpn_repo"),
    ("Dépôt abidsuhaib525-bot/v2rayExtractor", "https://github.com/abidsuhaib525-bot/v2rayExtractor", "vpn_repo"),
    ("Dépôt alihusains/sstp-vpn", "https://github.com/alihusains/sstp-vpn", "vpn_repo"),
    ("Dépôt kim1232aa/cf-sstp-nodes", "https://github.com/kim1232aa/cf-sstp-nodes", "vpn_repo"),
    ("Dépôt farshid78/Free-v2ray-Configs", "https://github.com/farshid78/Free-v2ray-Configs", "vpn_repo"),
    ("Dépôt WayhomeZ/v2ray_to_Clash", "https://github.com/WayhomeZ/v2ray_to_Clash", "vpn_repo"),
    ("Dépôt mrdevmohamed/v2ray-configs", "https://github.com/mrdevmohamed/v2ray-configs", "vpn_repo"),
    ("Dépôt RichTiTAN/V2rayTested", "https://github.com/RichTiTAN/V2rayTested", "vpn_repo"),
    ("Dépôt cyrusalbert/ArashOnline-GO", "https://github.com/cyrusalbert/ArashOnline-GO", "vpn_repo"),
    ("Dépôt Croissant-API/OVPN-Configs-scraper", "https://github.com/Croissant-API/OVPN-Configs-scraper", "vpn_repo"),
    ("Dépôt ezedin63/vpngate-mirror", "https://github.com/ezedin63/vpngate-mirror", "vpn_repo"),
    ("Dépôt xiaozeng2515/vpngate-jp-sub", "https://github.com/xiaozeng2515/vpngate-jp-sub", "vpn_repo"),
    ("Dépôt zjllansehaiyang/vpngate-sub", "https://github.com/zjllansehaiyang/vpngate-sub", "vpn_repo"),
    ("Dépôt rvhtregethub-wq/VPNCLIENTPRO3-VPNGATE", "https://github.com/rvhtregethub-wq/VPNCLIENTPRO3-VPNGATE", "vpn_repo"),
    ("Dépôt sunxin1987/vpngate-home-nodes", "https://github.com/sunxin1987/vpngate-home-nodes", "vpn_repo"),
    ("Dépôt 2061969365/my-vpngate-pool", "https://github.com/2061969365/my-vpngate-pool", "vpn_repo"),
    ("Dépôt douyuyin123-bit/vpngate-us-mirror", "https://github.com/douyuyin123-bit/vpngate-us-mirror", "vpn_repo"),
    ("Dépôt kiehr1/vpngate", "https://github.com/kiehr1/vpngate", "vpn_repo"),
    ("Dépôt tdxf1/vpngate-sync", "https://github.com/tdxf1/vpngate-sync", "vpn_repo"),
    ("Dépôt pvKaLeed/thock-vpngate", "https://github.com/pvKaLeed/thock-vpngate", "vpn_repo"),
    ("Dépôt hadi3146/vpngate-mirrors", "https://github.com/hadi3146/vpngate-mirrors", "vpn_repo"),
    ("Dépôt badlucknoman/vpngate-api", "https://github.com/badlucknoman/vpngate-api", "vpn_repo"),
    ("Dépôt Ahriman117/vpngate-cache", "https://github.com/Ahriman117/vpngate-cache", "vpn_repo"),
    ("Dépôt x1a0wuu/vpngate-home", "https://github.com/x1a0wuu/vpngate-home", "vpn_repo"),
    ("Dépôt wanin/aimili-vpngate", "https://github.com/wanin/aimili-vpngate", "vpn_repo"),
    ("Dépôt AriyanMLZM/github-v2ray-configs", "https://github.com/AriyanMLZM/github-v2ray-configs", "vpn_repo"),
    ("Dépôt pctaha501-create/FreeVPN-Subscription-Mirror", "https://github.com/pctaha501-create/FreeVPN-Subscription-Mirror", "vpn_repo"),
    ("Dépôt alirzza9/ConfigsHUB-VLESS", "https://github.com/alirzza9/ConfigsHUB-VLESS", "vpn_repo"),
    ("Dépôt VPNforWindowsSub/configs", "https://github.com/VPNforWindowsSub/configs", "vpn_repo"),
    ("Dépôt SeyedZellollahi/V2ray-Collector", "https://github.com/SeyedZellollahi/V2ray-Collector", "vpn_repo"),
    ("Dépôt vxstream/SkyVPN", "https://github.com/vxstream/SkyVPN", "vpn_repo"),
    ("Dépôt Pawdroid/Free-servers", "https://github.com/Pawdroid/Free-servers", "vpn_repo"),
    ("Dépôt chengaopan/AutoMergePublicNodes", "https://github.com/chengaopan/AutoMergePublicNodes", "vpn_repo"),
    ("Dépôt awesome-vpn/awesome-vpn", "https://github.com/awesome-vpn/awesome-vpn", "vpn_repo"),
    ("Dépôt free18/v2ray", "https://github.com/free18/v2ray", "vpn_repo"),
    ("Dépôt VPN-Subcription-Links/ClashX-V2Ray-TopFreeProxy", "https://github.com/VPN-Subcription-Links/ClashX-V2Ray-TopFreeProxy", "vpn_repo"),
    ("Dépôt Barabama/FreeNodes", "https://github.com/Barabama/FreeNodes", "vpn_repo"),
    ("Dépôt snakem982/proxypool", "https://github.com/snakem982/proxypool", "vpn_repo"),
    ("Dépôt shaoyouvip/free", "https://github.com/shaoyouvip/free", "vpn_repo"),
    ("Dépôt Au1rxx/free-vpn-subscriptions", "https://github.com/Au1rxx/free-vpn-subscriptions", "vpn_repo"),
    ("Dépôt ermaozi01/free_clash_vpn", "https://github.com/ermaozi01/free_clash_vpn", "vpn_repo"),
    ("Dépôt dongchengjie/airport", "https://github.com/dongchengjie/airport", "vpn_repo"),
    ("Dépôt ts-sf/fly", "https://github.com/ts-sf/fly", "vpn_repo"),
    ("Dépôt gslege/CloudflareIP", "https://github.com/gslege/CloudflareIP", "vpn_repo"),
    ("Dépôt zhuhaiuk/free-nodes", "https://github.com/zhuhaiuk/free-nodes", "vpn_repo"),
    ("Dépôt cbusifabcap/daily_free_vpn", "https://github.com/cbusifabcap/daily_free_vpn", "vpn_repo"),
    ("Dépôt kooker/FreeSubsCheck", "https://github.com/kooker/FreeSubsCheck", "vpn_repo"),
    ("Dépôt mmpx12/proxy-list", "https://github.com/mmpx12/proxy-list", "vpn_repo"),
    ("Dépôt Mahdi0024/ProxyCollector", "https://github.com/Mahdi0024/ProxyCollector", "vpn_repo"),
    ("Dépôt MhdiTaheri/V2rayCollector_Py", "https://github.com/MhdiTaheri/V2rayCollector_Py", "vpn_repo"),
    ("Dépôt junjun266/FreeProxyGo", "https://github.com/junjun266/FreeProxyGo", "vpn_repo"),
    ("Dépôt Re0XIAOPA/AutoScrapeFreeNodes", "https://github.com/Re0XIAOPA/AutoScrapeFreeNodes", "vpn_repo"),
    ("Dépôt 4n0nymou3/multi-proxy-config-fetcher", "https://github.com/4n0nymou3/multi-proxy-config-fetcher", "vpn_repo"),
    ("Dépôt nodesfree/v2raynode", "https://github.com/nodesfree/v2raynode", "vpn_repo"),
    ("Dépôt rtwo2/FastNodes", "https://github.com/rtwo2/FastNodes", "vpn_repo"),
    ("Dépôt vorz1k/v2box", "https://github.com/vorz1k/v2box", "vpn_repo"),
    ("Dépôt MustafaBaqer/VestraNet-Nodes", "https://github.com/MustafaBaqer/VestraNet-Nodes", "vpn_repo"),
    ("Dépôt nodesfree/clashnode", "https://github.com/nodesfree/clashnode", "vpn_repo"),
    ("Dépôt yy1588133/proxy-pool", "https://github.com/yy1588133/proxy-pool", "vpn_repo"),
    ("Dépôt WLget/V2ray_free", "https://github.com/WLget/V2ray_free", "vpn_repo"),
    ("Dépôt lanzm/MetaFetch", "https://github.com/lanzm/MetaFetch", "vpn_repo"),
    ("Dépôt v2raynnodes/v2rayfree", "https://github.com/v2raynnodes/v2rayfree", "vpn_repo"),
    ("Dépôt liangshengyong/LanWan", "https://github.com/liangshengyong/LanWan", "vpn_repo"),
    ("Dépôt LeilaoMi/AutoMergePublicNodes-Optimized", "https://github.com/LeilaoMi/AutoMergePublicNodes-Optimized", "vpn_repo"),
    ("Dépôt nodesradar/nodesradar-en", "https://github.com/nodesradar/nodesradar-en", "vpn_repo"),
    ("Dépôt TelegaVPN/free-vpn-keys", "https://github.com/TelegaVPN/free-vpn-keys", "vpn_repo"),
    ("Dépôt haiwanai/free-nodes", "https://github.com/haiwanai/free-nodes", "vpn_repo"),
    ("Dépôt ishalumi/proxy-node-collector", "https://github.com/ishalumi/proxy-node-collector", "vpn_repo"),
    ("Dépôt svinakraft-maker/FlareFeed", "https://github.com/svinakraft-maker/FlareFeed", "vpn_repo"),
    ("Dépôt ninjastrikers/nexus-nodes", "https://github.com/ninjastrikers/nexus-nodes", "vpn_repo"),
    ("Dépôt nodesradar/nodesradar-zh", "https://github.com/nodesradar/nodesradar-zh", "vpn_repo"),
    ("Dépôt ermaozi/get_subscribe", "https://github.com/ermaozi/get_subscribe", "vpn_repo"),
    ("Dépôt OutlineFoundation/outline-apps", "https://github.com/OutlineFoundation/outline-apps", "vpn_repo"),
    ("Dépôt roosterkid/openproxylist", "https://github.com/roosterkid/openproxylist", "vpn_repo"),
    ("Dépôt hello-world-1989/cn-news", "https://github.com/hello-world-1989/cn-news", "vpn_repo"),
    ("Dépôt Argh94/V2RayAutoConfig", "https://github.com/Argh94/V2RayAutoConfig", "vpn_repo"),
    ("Dépôt tiagorrg/vless-checker", "https://github.com/tiagorrg/vless-checker", "vpn_repo"),
    ("Dépôt histeenn/VLESS-PO-GRIBI", "https://github.com/histeenn/VLESS-PO-GRIBI", "vpn_repo"),
    ("Dépôt Kolandone/v2raycollector", "https://github.com/Kolandone/v2raycollector", "vpn_repo"),
    ("Dépôt Jungley8/subconverter-ng", "https://github.com/Jungley8/subconverter-ng", "vpn_repo"),
    ("Dépôt LoneKingCode/free-proxy-db", "https://github.com/LoneKingCode/free-proxy-db", "vpn_repo"),
    ("Dépôt flaafix/AetrisVPN", "https://github.com/flaafix/AetrisVPN", "vpn_repo"),
    ("Dépôt Arianlavi/RebeldevConfig", "https://github.com/Arianlavi/RebeldevConfig", "vpn_repo"),
    ("Dépôt freenodess/freenodess", "https://github.com/freenodess/freenodess", "vpn_repo"),
    ("Dépôt lerjtl/Testfree", "https://github.com/lerjtl/Testfree", "vpn_repo"),
    ("Dépôt marshall888666/free_clash_subscribe", "https://github.com/marshall888666/free_clash_subscribe", "vpn_repo"),
    ("Dépôt vsvavan2/vpn-config-rkn", "https://github.com/vsvavan2/vpn-config-rkn", "vpn_repo"),
    ("Dépôt Darmioniks/proxy-and-vless-collector", "https://github.com/Darmioniks/proxy-and-vless-collector", "vpn_repo"),
    ("Dépôt tglaoshiji/freenodes", "https://github.com/tglaoshiji/freenodes", "vpn_repo"),
    ("Dépôt g-hunter-g/awesome-vpn", "https://github.com/g-hunter-g/awesome-vpn", "vpn_repo"),
    ("Dépôt LalatinaHub/LatinaSub", "https://github.com/LalatinaHub/LatinaSub", "vpn_repo"),
    ("Dépôt LeemonWorks/HiProx", "https://github.com/LeemonWorks/HiProx", "vpn_repo"),
    ("Dépôt chenzhihan1751-cyber/node-sub-zixf", "https://github.com/chenzhihan1751-cyber/node-sub-zixf", "vpn_repo"),
    ("Dépôt grisha-seleznev/free-vless-keys-russia", "https://github.com/grisha-seleznev/free-vless-keys-russia", "vpn_repo"),
    ("Dépôt rekt0ro/ProxyRift", "https://github.com/rekt0ro/ProxyRift", "vpn_repo"),
    ("Dépôt kuuvahki-labs/sandrone", "https://github.com/kuuvahki-labs/sandrone", "vpn_repo"),
]


def get_bytes(url, timeout=15, max_bytes=8_000_000):
    url = urllib.parse.quote(url, safe=":/?&=%@#+,;~")
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read(max_bytes)


def get(url, timeout=15, max_bytes=8_000_000):
    return get_bytes(url, timeout, max_bytes).decode("utf-8", "replace")


def drain_handles():
    with _LOCK:
        d = set(HANDLES)
        HANDLES.clear()
    return d


def drain_ovpn():
    with _LOCK:
        d = dict(OVPN_FILES)
        OVPN_FILES.clear()
    return d


# ------------------------------------------------------------------ OpenVPN
def parse_ovpn(text, tag=""):
    """Lit un fichier .ovpn ; renvoie son lien openvpn:// (ou None s'il est inutilisable)."""
    if len(text) > 200_000 or "<ca>" not in text:
        return None
    m = re.search(r"^[ \t]*remote[ \t]+([A-Za-z0-9.\-]+)[ \t]+(\d{1,5})(?:[ \t]+(udp|tcp)\w*)?", text, re.M | re.I)
    if not m:
        return None
    p = re.search(r"^[ \t]*proto[ \t]+(udp|tcp)", text, re.M | re.I)
    proto = (m.group(3) or (p.group(1) if p else "udp")).lower()
    uri = f"openvpn://{m.group(1).lower()}:{m.group(2)}?proto={proto}"
    with _LOCK:
        OVPN_FILES[uri] = text
    return uri + (f"#{urllib.parse.quote(tag)}" if tag else "")


def parse_vpngate_csv(text):
    out = []
    for line in text.splitlines():
        c = line.split(",")
        if len(c) < 15 or line.startswith(("#", "*")):
            continue
        try:
            u = parse_ovpn(base64.b64decode(c[-1].strip() + "==").decode("utf-8", "ignore"), f"{c[6]} {c[0]}")
        except Exception:
            continue
        if u:
            out.append(u)
    return out


def parse_b64_ovpn(text):
    """JSON / CSV / YAML quelconque contenant des .ovpn encodés en base64."""
    out = []
    for b in B64_BIG.findall(text.replace("\\/", "/")):
        try:
            head = base64.b64decode(b[:400])  # un .ovpn est du texte simple : on écarte vite tout le reste
            if b"://" in head or not head.isascii() or b"\x00" in head:
                continue
            t = base64.b64decode(b + "=" * (-len(b) % 4)).decode("utf-8", "ignore")
        except Exception:
            continue
        u = parse_ovpn(t) if "remote " in t else None
        if u:
            out.append(u)
    return out


# ------------------------------------------------------------------ pages listant des serveurs
def parse_vpngate_html(text):
    """Tableau de vpngate.net et miroirs : SSTP, L2TP/IPsec et SoftEther (identifiants publics vpn/vpn)."""
    out = []
    for row in text.split("<tr")[1:]:
        m = re.search(r">([\w\-]+\.opengw\.net)<", row)
        if not m:
            continue
        host = m.group(1).lower()
        cc = re.search(r"flags/([A-Z]{2})\.png", row)
        tag = "#" + (cc.group(1) if cc else "VPNGate")
        s = re.search(r"howto_sstp.*?>([\w\-]+\.opengw\.net)(?::(\d+))?<", row, re.S)
        if s:
            out.append(f"sstp://vpn:vpn@{s.group(1).lower()}:{s.group(2) or 443}{tag}")
        s = re.search(r"howto_softether.*?TCP: (\d+)", row, re.S)
        if s and s.start() < row.find("SSL-VPN") + 200:
            out.append(f"softether://vpn:vpn@{host}:{s.group(1)}{tag}")
        if "howto_l2tp" in row:
            out.append(f"l2tp://vpn:vpn@{host}:1701?psk=vpn{tag}")
    return out


def parse_chips(text):
    """vpnhub.me : boutons data-protocol / data-host / data-tcp."""
    out = []
    for b in re.findall(r"<button[^>]*data-protocol=[^>]*>", text):
        d = dict(re.findall(r'data-([\w-]+)="([^"]*)"', b))
        h = d.get("host", "").lower()
        if d.get("supported") != "1" or not h:
            continue
        cred = f"{d.get('username') or 'vpn'}:{d.get('password') or 'vpn'}"
        port, p = d.get("tcp", ""), d["protocol"]
        if p == "sstp":
            out.append(f"sstp://{cred}@{h}:{port or 443}")
        elif p == "ssl" and port.isdigit() and port != "0":
            out.append(f"softether://{cred}@{h}:{port}")
        elif p == "l2tp":
            out.append(f"l2tp://{cred}@{h}:1701?psk={d.get('secret') or 'vpn'}")
    return out


def find_uris(text):
    t = _html.unescape(text).replace("\\/", "/").replace("\\u0026", "&")
    out = [u.rstrip(",;'\")") for u in URI.findall(t)]
    if not out:
        s = "".join(text.split())
        if len(s) > 60 and re.fullmatch(r"[A-Za-z0-9+/=_\-]+", s):
            try:
                d = base64.b64decode(s.replace("-", "+").replace("_", "/") + "==").decode("utf-8", "ignore")
                out = URI.findall(d)
            except Exception:
                pass
    return [u for u in out if "@" in u or u.startswith(("vmess://", "ssr://", "ss://"))]


def parse_any(text, clash=None):
    """Reconnaît le format tout seul."""
    if "#HostName,IP," in text[:300] or "*vpn_servers" in text[:200]:
        return parse_vpngate_csv(text)
    out = []
    if "<ca>" in text and re.search(r"^\s*remote\s", text, re.M):
        u = parse_ovpn(text)
        return [u] if u else []
    if "opengw.net" in text and "howto_" in text:
        out += parse_vpngate_html(text)
    if "data-protocol=" in text:
        out += parse_chips(text)
    out += parse_b64_ovpn(text)
    out += find_uris(text)
    if clash and "proxies:" in text:
        try:
            out += clash(text)
        except Exception:
            pass
    return list(dict.fromkeys(out))


# ------------------------------------------------------------------ récupération par type de source
def fetch_paged(url, stop, clash, workers=6):
    """url contient {a-b} : pages a à b."""
    m = re.search(r"\{(\d+)-(\d+)\}", url)
    urls = [url.replace(m.group(0), str(i)) for i in range(int(m.group(1)), int(m.group(2)) + 1)]
    out, ok = [], 0

    def one(u):
        if stop():
            return None
        try:
            return parse_any(get(u), clash)
        except Exception:
            return None
    with ThreadPoolExecutor(workers) as ex:
        for r in ex.map(one, urls):
            if r is not None:
                ok += 1
                out += r
    if not ok:
        raise OSError("aucune page lisible")
    return out


def fetch_repo(url, clash, max_zip=40_000_000):
    """Dépôt GitHub entier (archive zip, hors quota API) : .ovpn, listes, abonnements."""
    m = re.match(r"https://github\.com/([^/]+)/([^/]+)", url)
    raw = get_bytes(f"https://codeload.github.com/{m.group(1)}/{m.group(2)}/zip/HEAD", timeout=30, max_bytes=max_zip)
    out, budget = [], 150_000_000
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for i in z.infolist():
            n = i.filename.lower()
            if i.is_dir() or i.file_size > 15_000_000 or not re.search(r"\.(ovpn|csv|json|txt|ya?ml|conf|md)$|/[^./]+$", n) \
                    or re.search(r"(node_modules|package(-lock)?\.json|/\.github/)", n):
                continue
            budget -= i.file_size
            if budget < 0:
                break
            try:
                t = z.read(i).decode("utf-8", "replace")
                hs = channel_discovery.extract_handles(t, loose_json=bool(re.search(r"channel|telegram|tg", n)))
                with _LOCK:
                    HANDLES.update(hs)
                out += parse_any(t, clash)
            except Exception:
                continue
    return list(dict.fromkeys(out))


SUBPAGE = re.compile(r"(server|config|node|vless|vmess|trojan|shadowsocks|outline|/keys?/|free|jiedian|clash|v2ray|sub|/p/|post|article|archives|\d{3,})", re.I)
SKIP_PAGE = re.compile(r"\.(css|js|png|jpe?g|svg|ico|webp|gif|woff2?|xml|apk|exe|zip|dmg)(\?|$)|/(login|register|account|privacy|terms|about|contact|tag|tags|category|feed|wp-json|cdn-cgi|page)(/|$)", re.I)


def fetch_site(url, stop, clash, max_pages=20, max_subs=15):
    """Site de nœuds : page d'accueil + derniers articles/fiches du même site + fichiers d'abonnement cités."""
    host = urllib.parse.urlsplit(url).netloc.removeprefix("www.")
    body = get(url, max_bytes=3_000_000)
    out, subs, pages = list(parse_any(body, clash)), [], []

    def scan(b):
        subs.extend(SUBFILE.findall(_html.unescape(b).replace("\\/", "/")))
    scan(body)
    for h in re.findall(r"""href=["']?([^"'\s>#]+)""", body):
        u = urllib.parse.urljoin(url, _html.unescape(h))
        sp = urllib.parse.urlsplit(u)
        if sp.netloc.removeprefix("www.") == host and u.rstrip("/") != url.rstrip("/") and SUBPAGE.search(sp.path) and not SKIP_PAGE.search(sp.path):
            pages.append(u)
    # les adresses datées/numérotées (articles et fiches) d'abord
    pages = sorted(dict.fromkeys(pages), key=lambda u: 0 if re.search(r"\d{3,}", u) else 1)[:max_pages]

    def one(u):
        if stop():
            return ""
        try:
            return get(u, timeout=10, max_bytes=3_000_000)
        except Exception:
            return ""
    with ThreadPoolExecutor(4) as ex:
        for b in ex.map(one, pages):
            if b:
                out += parse_any(b, clash)
                scan(b)
        good = [s for s in dict.fromkeys(subs) if not re.search(r"(robots|ads|license|security)\.txt", s, re.I)][:max_subs]
        for b in ex.map(one, good):
            if b:
                out += parse_any(b, clash)
    return list(dict.fromkeys(out))


KINDS = ("vpn_list", "vpn_pages", "vpn_repo", "vpn_site")


def fetch(url, kind, stop=lambda: False, clash=None):
    if kind == "vpn_pages":
        return fetch_paged(url, stop, clash)
    if kind == "vpn_repo":
        with _REPO_SLOTS:
            return [] if stop() else fetch_repo(url, clash)
    if kind == "vpn_site":
        with _SITE_SLOTS:
            return [] if stop() else fetch_site(url, stop, clash)
    return parse_any(get(url, timeout=25), clash)


# ------------------------------------------------------------------ découverte automatique
REPO_QUERIES = ["vpngate", "ovpn configs", "free openvpn", "openvpn servers list", "sstp vpn", "softether servers", "free vpn configs",
                "v2ray configs", "vless configs", "vmess subscription", "v2ray collector", "xray configs", "hysteria2 configs", "free nodes",
                "clash free nodes", "免费节点", "节点 订阅", "翻墙 节点", "clash 订阅", "shadowsocks free", "sing-box subscription", "reality configs",
                "бесплатный vpn", "vless ключи", "vpn конфиги", "белые списки vless", "کانفیگ v2ray", "فیلترشکن", "telegram v2ray scraper",
                "warp wireguard configs", "outline keys", "trojan configs", "proxy aggregator nodes", "nekobox subscription", "v2rayng subscription"]
HOME_QUERIES = ["免费节点", "clash 节点", "v2ray free nodes", "free vpn", "vless", "openvpn free"]
HOST_SKIP = re.compile(r"(tinyurl|ghproxy|bing|microsoft|msn|google|facebook|youtube|w3|schema|github|gitlab|wikipedia|reddit|zhihu|baidu|apple|amazon|twitter|x|t|telegram|"
                       r"cloudflare|cloudflareinsights|googletagmanager|googleapis|gstatic|jsdelivr|unpkg|jquery|bootstrapcdn|gravatar|wordpress|blogger|medium|quora|nordvpn|expressvpn|surfshark|protonvpn|cyberghostvpn|techradar|cnet|pcmag|alternativeto|softonic|scribd|stackoverflow|linkedin|"
                       r"instagram|tiktok|pinterest|naver|yahoo|yandex|bilibili|csdn|habr)\.(com|org|net|me|ru|cn|co|io)$", re.I)


def discover_repos(token="", known=(), clash=None, log=lambda m: None, queries=9, workers=6, limit=150):
    """Dépôts GitHub mis à jour récemment, testés en vrai (archive téléchargée et lue)."""
    import random
    import time
    since = time.strftime("%Y-%m-%d", time.gmtime(time.time() - 4 * 86400))
    head = dict(UA, Accept="application/vnd.github+json")
    if token:
        head["Authorization"] = f"Bearer {token}"
        queries = 28
    qs = random.sample(REPO_QUERIES, min(queries, len(REPO_QUERIES)))
    names = {}
    for q in qs:
        try:
            u = f"https://api.github.com/search/repositories?q={urllib.parse.quote(q + ' pushed:>' + since)}&sort=updated&per_page=100"
            with urllib.request.urlopen(urllib.request.Request(u, headers=head), timeout=15) as r:
                for it in json.load(r)["items"]:
                    if it.get("size", 0) > 0:  # taille de l'historique ; l'archive, elle, est plafonnée
                        names[f"https://github.com/{it['full_name']}"] = it.get("stargazers_count", 0)
        except Exception:
            continue
    known = set(known)
    todo = sorted((u for u in names if u not in known), key=lambda u: -names[u])[:limit]

    def one(u):
        try:
            return u, len(fetch_repo(u, clash, max_zip=15_000_000))
        except Exception:
            return u, 0
    with ThreadPoolExecutor(workers) as ex:
        good = [(u, n) for u, n in ex.map(one, todo) if n >= 5]
    log(f"Dépôts GitHub : {len(names)} trouvés, {len(todo)} nouveaux testés, {len(good)} contiennent vraiment des serveurs.")
    return [(f"Dépôt {u[19:]}"[:70], u, "vpn_repo") for u, n in good]


def _host(u):
    return urllib.parse.urlsplit(u).netloc.lower().removeprefix("www.")


def test_sites(urls, clash=None, workers=20):
    """Garde uniquement les sites qui donnent au moins 5 serveurs."""
    def one(u):
        root = "{0.scheme}://{0.netloc}/".format(urllib.parse.urlsplit(u))
        for x in dict.fromkeys((u, root)):
            try:
                n = len(fetch_site(x, lambda: False, clash, max_pages=8, max_subs=6))
                if n >= 5:
                    return x, n
            except Exception:
                continue
        return u, 0
    with ThreadPoolExecutor(workers) as ex:
        return [(u, n) for u, n in ex.map(one, urls) if n >= 5]


def discover_sites(known=(), clash=None, log=lambda m: None, workers=20, limit=250):
    """Nouveaux sites de nœuds : liens entre sites déjà connus + pages d'accueil de dépôts GitHub."""
    seen = {_host(u) for u in known}
    cand = {}

    def add(u):
        h = _host(u)
        base = h if h.endswith((".github.io", ".workers.dev", ".pages.dev", ".vercel.app", ".eu.org")) else ".".join(h.split(".")[-2:])
        if u.startswith("http") and h and h.isascii() and h not in seen and base not in seen and not HOST_SKIP.search(h):
            cand.setdefault(h, u)

    def links(u):
        try:
            return re.findall(r"""href=["']?(https?://[^"'\s>#]+)""", get(u, timeout=10, max_bytes=2_000_000))
        except Exception:
            return []
    with ThreadPoolExecutor(workers) as ex:
        for ls in ex.map(links, list(known)[:300]):
            for u in ls:
                add(_html.unescape(u))
    for q in HOME_QUERIES:
        try:
            for it in json.loads(get(f"https://api.github.com/search/repositories?q={urllib.parse.quote(q)}&sort=updated&per_page=100"))["items"]:
                add(it.get("homepage") or "")
        except Exception:
            break
    good = test_sites(list(cand.values())[:limit], clash, workers)
    log(f"Sites de serveurs VPN : {len(cand)} sites repérés, {len(good)} donnent vraiment des serveurs.")
    return [(f"Site {_host(u)}"[:70], u, "vpn_site") for u, n in good]
