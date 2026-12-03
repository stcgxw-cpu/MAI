"""MAI v0.9 — näidisrahaga ajalookatse. Vajab ainult Python 3.10+.

Käivita reeglitega: python3 MAI_katse.py
Võrdle üksikaktsiaid: python3 MAI_katse.py --stocks
Käivita AI-ga: python3 MAI_katse.py --model MUDELI_ID --months 12
AI-katse kasutab keskkonnamuutujat OPENAI_API_KEY ja tasulist OpenAI API-t.
Iga ajalookatse alustab puhta näidisportfelliga.
IBKR TWS demo, port 7497: python3 MAI_katse.py --ibkr-konto
IBKR päriskonto ülevaade: python3 MAI_katse.py --ibkr-konto --ibkr-live
IBKR täisaktsiate ostuplaan: python3 MAI_katse.py --ibkr-ostuplaan
IBKR API eelvaade demos: python3 MAI_katse.py --ibkr-whatif 1 153.50
IBKR API eelvaade päriskontol: python3 MAI_katse.py --ibkr-whatif 0.5 153.50 --ibkr-live
IBKR tasuline hinnapäring: python3 MAI_katse.py --ibkr-whatif 1 SNAPSHOT --ibkr-ticker NOW --ibkr-live
IBKR kinnitatav ost: python3 MAI_katse.py --ibkr-whatif 1 94.61 --ibkr-ticker NOW --ibkr-live --ibkr-osta 100
Maailma ETF-i otsing IBKR-is: python3 MAI_katse.py --ibkr-etf
Trading 212 DEMO: python3 MAI_katse.py --demo konto
Demokonto fondid: python3 MAI_katse.py --demo fondid
Eelvaade: python3 MAI_katse.py --demo ost --ticker TICKER --limit HIND
Esimese 425 € ostu eelvaateks lisa --makse algus, muidu kasutatakse 42,50 €.
Practice-võtmega ilma salajase võtmeta: python3 MAI_katse.py --demo konto --demo-key-only
Basic-režiim küsib puuduvad võtmed peidetult. Soovi korral saab kasutada
keskkonnamuutujaid T212_DEMO_KEY ja T212_DEMO_SECRET.
Juhend: https://docs.trading212.com/

Andmed: iSharesi päevased USD NAV-id (tooted 251882, 253743, 264659).
https://www.ishares.com/uk/individual/en/products/251882/
https://www.ishares.com/uk/individual/en/products/253743/
https://www.ishares.com/uk/individual/en/products/264659/
https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.xml
Iga kuu viimasel ühisel andmepäeval on NAV jagatud EKP USD/EUR kursiga.
NAV on fondi osaku puhasväärtus; börsihind ja tegelik täitmishind võivad erineda.
Fondisisesed kulud kajastuvad NAV-is. Mudel eeldab murdosakuid ning 0,5%
ostutasu. Hinnavahet, maksusid ega AI/API kulusid tulemusest ei lahutata.
"""

import argparse
from base64 import b64encode
from dataclasses import dataclass, field
from decimal import Decimal as D, InvalidOperation, ROUND_CEILING, ROUND_DOWN
from functools import partial
from getpass import getpass
from itertools import combinations
import json
import os
from pathlib import Path
import re
import sys
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen

NIMED = ("Maailm", "USA", "Arenevad")
ALG = D("1000")
MAKSE = D("100")
TASU = D("0.005")
PIIR = D("0.45")
OOTAB = "OOTAB"
NAV = """20181231,43.18713799,214.07811092,22.43185502
20190131,46.39346971,230.40845404,24.23329648
20190228,48.09487649,239.20893220,24.45545725
20190329,49.51484735,247.71491055,25.05850645
20190430,51.35602514,258.08093243,25.56840792
20190531,48.69767644,243.03329926,23.91324814
20190628,50.86524517,254.86092355,24.83865378
20190731,52.16326787,263.77876962,25.02610797
20190830,51.63102302,262.20128760,24.04720732
20190930,53.44758747,270.64277620,24.83594086
20191031,53.50115385,269.87845168,25.26019186
20191129,55.85429612,283.95120834,25.60151156
20191231,56.23579580,285.88068987,26.85367367
20200131,56.81271354,290.40709283,26.03449149
20200228,52.37281224,268.22110048,24.77234764
20200331,45.50738134,235.47723804,20.80397408
20200430,50.86409618,267.55529790,22.96971037
20200529,52.09298761,273.65211117,22.64274964
20200630,53.17993660,277.47829434,24.21200036
20200731,52.66907242,276.98783255,24.92618839
20200831,55.75497404,294.51881658,25.33205444
20200930,54.88956782,288.87225743,25.42007687
20201030,53.25085827,281.37259446,25.90508378
20201130,58.65294992,304.72224708,27.75580050
20201231,59.69482112,308.87321327,29.09564583
20210129,59.76250165,309.08669825,30.23260300
20210226,61.37541374,317.93861645,30.66150813
20210331,65.57612026,342.99496716,31.32487420
20210430,66.60183993,350.56190200,31.27157176
20210531,66.92359397,349.47191378,31.67198508
20210630,69.72458852,367.09061175,32.68381353
20210730,70.92993945,375.51548987,30.67514002
20210831,73.04666300,388.69504986,31.56836657
20210930,71.56012695,378.70171086,31.07119959
20211029,75.18084156,402.86579820,31.16345470
20211130,75.35164041,409.88924140,30.68103846
20211231,78.84179587,429.55853258,31.44834275
20220131,75.82697293,413.46188957,31.23607745
20220228,73.63256094,399.43438968,29.93407536
20220331,76.32522385,417.82610846,29.96610576
20220429,73.74305218,401.62488140,29.82419829
20220531,72.63632876,395.73815178,29.38617941
20220630,68.42428998,374.36895254,28.15631077
20220729,75.21850265,416.38496372,28.70835556
20220831,73.50289200,407.18105900,29.46179700
20220930,68.39370948,379.14515593,26.74784571
20221031,72.08357071,402.93104196,25.58559108
20221130,73.66543080,406.36176176,27.89694295
20221230,68.62666417,372.43939059,26.78536096
20230131,72.34072925,389.66149174,28.38182221
20230228,72.03244750,387.69196817,27.20388455
20230331,72.50778667,392.35209747,27.29537011
20230428,73.08312813,394.56827156,26.79603406
20230531,74.38427876,407.20205935,27.17760086
20230630,77.56039573,426.69754279,27.77480306
20230731,79.01578064,434.04084460,29.09111948
20230831,78.24150902,433.12361612,27.86445436
20230929,76.80867850,423.05397112,27.85469039
20231031,74.40361616,413.10729730,26.66984179
20231130,79.05901198,437.81123959,28.04020584
20231229,82.04640814,452.66348688,28.84778009
20240131,84.66586417,469.22454369,28.15393098
20240229,88.34230833,494.63633105,29.44310179
20240328,91.29691055,511.16017760,30.05978355
20240430,88.70187722,494.44804908,30.58462773
20240531,91.53901216,512.41777553,30.38494010
20240628,94.68303223,537.97221952,31.98731060
20240731,95.25811415,538.24301348,31.70525212
20240830,95.48614503,538.27266438,31.47588257
20240930,96.27971597,544.29685781,33.09651215
20241031,97.08921154,554.82302518,32.58703271
20241129,104.61266237,605.04819258,32.44954554
20241231,103.58299163,600.31939551,32.89634036
20250131,107.19324449,616.69516020,33.26327239
20250228,106.23218327,607.45394487,33.21568341
20250331,97.73234304,551.67653074,32.14925844
20250430,93.76372197,520.95671766,31.03360591
20250530,99.63927507,555.28452862,32.61148779
20250630,100.55797099,564.42296587,33.45047952
20250731,104.29752053,590.78932902,34.84962520
20250829,105.07129010,591.67490221,34.76957626
20250930,107.67864577,608.80103058,36.72705051
20251031,111.61602735,633.04234897,38.77477497
20251128,111.82506052,633.79175255,37.85567526
20251231,110.96471489,624.10294383,38.27059149"""


def andmed():
    for row in NAV.splitlines():
        date, *prices = row.split(",")
        yield date, dict(zip(NIMED, map(D, prices), strict=True))


def vastus(model, task, data, choices):
    schema = {
        "type": "object",
        "properties": {"otsus": {"type": "string", "enum": list(choices)},
                       "pohjus": {"type": "string"}},
        "required": ["otsus", "pohjus"],
        "additionalProperties": False,
    }
    payload = {
        "model": model,
        "instructions": task + " Selgita lühidalt eesti keeles. Kasuta üksnes antud andmeid.",
        "input": json.dumps(data, ensure_ascii=False),
        "text": {"format": {"type": "json_schema", "name": "mai_otsus",
                            "strict": True, "schema": schema}},
    }
    request = Request(
        "https://api.openai.com/v1/responses",
        data=json.dumps(payload).encode(),
        headers={"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"],
                 "Content-Type": "application/json"},
    )
    with urlopen(request, timeout=60) as response:
        reply = json.load(response)
    if reply.get("status") != "completed":
        raise ValueError("OpenAI vastus jäi poolikuks.")
    for item in reply.get("output", []):
        for content in item.get("content", []):
            if content.get("type") == "output_text":
                result = json.loads(content["text"])
                if result["otsus"] in choices and isinstance(result["pohjus"], str):
                    return result["otsus"], result["pohjus"]
    raise ValueError("OpenAI ei andnud lubatud otsust.")


@dataclass
class Portfell:
    raha: D = ALG
    osakud: dict = field(default_factory=lambda: dict.fromkeys(NIMED, D(0)))
    eelmine: D = ALG
    indeks: D = D(1)
    tipp: D = D(1)
    langus: D = D(0)
    tasud: D = D(0)

    def samm(self, valik, hinnad, *, piirang=True):
        vara = self.raha + sum(self.osakud[n] * hinnad[n] for n in NIMED)
        self.indeks *= vara / self.eelmine
        self.raha += MAKSE
        vara += MAKSE
        otsus = OOTAB
        if valik in NIMED:
            ost = MAKSE / (1 + TASU)
            tasu = MAKSE - ost
            uus_osakaal = (self.osakud[valik] * hinnad[valik] + ost) / (vara - tasu)
            if piirang and uus_osakaal > PIIR:
                otsus = f"{OOTAB} (osakaalupiir)"
            else:
                self.raha -= MAKSE
                self.osakud[valik] += ost / hinnad[valik]
                self.tasud += tasu
                self.indeks *= (vara - tasu) / vara
                vara -= tasu
                otsus = f"OST {valik}"
        self.eelmine = vara
        self.tipp = max(self.tipp, self.indeks)
        self.langus = max(self.langus, 1 - self.indeks / self.tipp)
        return otsus


def katse(history, months, model=None):
    portfolios = [Portfell(), Portfell(), Portfell()]
    veto_count = 0
    start = max(3, len(history) - 1 - months)
    for i in range(start, len(history) - 1):
        date, current = history[i]
        execution, prices = history[i + 1]
        change = {n: current[n] / history[i - 1][1][n] - 1 for n in NIMED}
        decline = {
            n: 1 - current[n] / max(row[1][n] for row in history[i-3:i+1])
            for n in NIMED
        }
        if model:
            data = {"seisuga": date, "kuu_muutus": {n: str(change[n]) for n in NIMED},
                    "langus_4_kuu_tipust": {n: str(decline[n]) for n in NIMED}}
            valik, pohjus = vastus(
                model, "Vali katses üks ETF ostuks või OOTAB. Eesmärk on pikaajaline kogumine.",
                data, (*NIMED, OOTAB),
            )
            veto, selgitus = ("LUBA", "")
            if valik != OOTAB:
                veto, selgitus = vastus(
                    model, "Otsi pakutud ostu nõrkusi. Vasta LUBA või OOTAB.",
                    {**data, "pakutud_ost": valik}, ("LUBA", OOTAB),
                )
        else:
            valik = max(change, key=change.get)
            if change[valik] <= 0:
                valik = OOTAB
            pohjus = "Suurim positiivne kuumuutus või oota."
            veto = OOTAB if valik != OOTAB and decline[valik] >= D("0.1") else "LUBA"
            selgitus = "Vähemalt 10% allpool nelja kuu tippu." if veto == OOTAB else ""
        veto_count += veto == OOTAB
        a, b, c = portfolios
        one = a.samm(valik, prices)
        two = b.samm(OOTAB if veto == OOTAB else valik, prices)
        bench = c.samm("Maailm", prices, piirang=False)
        print(f"{date} → {execution} | {one} | {two} | {bench}")
        print(f"  Analüütik: {pohjus}" + (f" Vastuvaidleja: {selgitus}" if selgitus else ""))
    print(f"\nVastuvaidleja lükkas tagasi {veto_count} ettepanekut.")
    for label, p in zip(("Üks roll", "Kaks rolli", "Võrdlus"), portfolios, strict=True):
        print(f"{label}: {p.eelmine:.2f} € | ostutasud {p.tasud:.2f} € | "
              f"ajaga kaalutud tootlus {p.indeks - 1:.2%} | suurim kuulõpu langus {p.langus:.2%}")


# Kuu viimane ühine andmepäev. ETF-id: iShares SWDA, RBOT, BTEC (USD NAV).
# Aktsiad: Nasdaq Historical (USD sulgemishind, splittidega korrigeeritud,
# aktsiadividendid eraldi lisamata). USD/EUR: EKP eurofxref-hist.xml.
STOCK_NAV = """20181231,43.18713799,5.41522009,3.78528472,2.91484716,16.12227074,144.72489083,262.81222707,326.20087336
20190131,46.39346971,6.03114206,4.27654857,3.12830780,21.24825905,166.18210306,290.54665738,373.66817549
20190228,48.09487649,6.40299404,4.41921251,3.37815347,20.61142256,165.33812193,287.32480729,377.31254380
20190329,49.51484735,6.62430174,4.45240943,3.99554962,22.71473075,163.72941700,210.39608367,365.48286604
20190430,51.35602514,7.08844090,4.24234356,4.03369585,24.63005883,150.63291139,204.35015154,305.88340168
20190531,48.69767644,6.25599139,4.00945924,3.03694736,24.58075509,149.02699309,196.65500852,270.57662990
20190628,50.86524517,6.68012742,4.29233216,3.60782074,26.68717047,161.14235501,205.50966608,275.04393673
20190731,52.16326787,6.83697964,4.24485338,3.78262039,27.30696798,149.42157654,213.27235226,273.30284279
20190830,51.63102302,6.59711852,4.17704331,3.79467198,28.49764407,163.12069590,199.12105835,262.82167452
20190930,53.44758747,6.94991367,4.09548811,3.99651024,26.62319772,155.58820828,213.81210396,254.75250253
20191031,53.50115385,7.10178411,4.30634481,4.50555854,30.41958042,175.25551372,267.80527165,274.59207459
20191129,55.85429612,7.43750228,4.87373247,4.93398288,35.64924422,201.92132581,273.00127481,336.00437079
20191231,56.23579580,7.60424070,4.80670376,5.23633612,40.82250312,194.89941250,264.13565960,334.23535695
20200131,56.81271354,7.57412685,4.61143232,5.34817228,42.52623959,205.43792979,243.25913862,305.77271082
20200228,52.37281224,6.99734171,4.65850779,6.15086089,41.43208527,204.09037078,280.94196957,405.00136649
20200331,45.50738134,5.99259675,4.41849945,6.01496897,41.51150055,217.18692954,288.77327492,445.68273092
20200430,50.86409618,7.01673593,5.11803420,6.71846267,48.17028319,230.96726738,272.92203016,483.52335417
20200529,52.09298761,7.46643858,5.42163973,7.97009698,48.31178161,258.58477011,275.76329023,550.29633621
20200630,53.17993660,7.73380693,5.48003215,8.48169316,46.98160386,259.25165208,238.92659403,556.92980889
20200731,52.66907242,7.70017302,5.09052752,8.95914922,65.35280216,229.57461175,231.84503714,533.48244429
20200831,55.75497404,8.11298241,5.09754355,11.20142379,76.06365159,233.76884422,240.90452261,519.20435511
20200930,54.88956782,8.18186454,5.19265716,11.55662795,70.02903997,232.42227537,242.29586607,478.11752648
20201030,53.25085827,8.27608224,5.00225765,10.71465208,64.36142930,178.11591725,215.48127885,464.66062575
20201130,58.65294992,9.33936227,5.42985309,11.18656093,77.34557596,190.10851419,200.47579299,430.74290484
20201231,59.69482112,9.65964388,5.54084508,10.63890473,74.73718523,192.60044006,199.54363948,393.70059490
20210129,59.76250165,9.89129038,5.95065013,10.70352670,70.56690837,188.76071193,232.86914964,415.16150297
20210226,61.37541374,10.03345764,5.82037373,11.31466051,69.72197013,175.35681874,225.12993977,371.72675522
20210331,65.57612026,10.27709936,5.76094072,11.38447761,66.95095949,183.27505330,238.59275053,403.53091684
20210430,66.60183993,10.26854660,5.75512581,12.42302599,67.55504056,180.59923854,221.26303592,398.36119848
20210528,67.33214050,10.24456679,5.61459315,13.37876791,65.95289079,171.82507000,220.29319717,413.79509142
20210630,69.72458852,10.95083642,6.19695220,16.83145406,79.03904409,169.66509593,291.37495793,469.99326826
20210730,70.92993945,11.17761416,6.17933479,16.39811622,89.30283408,169.52316878,274.77083509,483.23101505
20210831,73.04666300,11.58545124,6.46549434,18.91583573,93.56092615,169.24961974,286.38668244,569.03836404
20210930,71.56012695,11.32859314,6.28560152,17.89100959,88.86777787,156.65428794,244.39934364,522.65307885
20211029,75.18084156,11.88801116,6.13101417,21.95534564,103.24602834,158.80635466,229.00815801,549.54057535
20211130,75.35164041,12.31543782,6.03640764,28.75649036,139.37340491,164.51641292,207.46281792,560.17776996
20211231,78.84179587,12.66466449,5.97911090,25.96768497,127.05279887,193.89016422,211.83118488,557.58431927
20220131,75.82697293,11.06612137,5.34969523,21.94872714,102.41125852,217.86482610,202.58157046,545.52707063
20220228,73.63256094,10.62678811,5.11676043,21.77426556,110.13483347,205.39333869,188.41860880,552.15644254
20220331,76.32522385,10.70651473,5.38369426,24.57976759,98.49563102,235.08692911,189.71263850,629.15052698
20220429,73.74305218,9.86565465,5.11683112,17.59677419,81.13851992,259.22201139,196.81214421,625.34155598
20220531,72.63632876,9.61730048,4.97413610,17.42929151,95.08074302,250.77009241,186.68906935,620.49845982
20220630,68.42428998,8.74914316,5.18392510,14.59420429,73.62087224,271.29103687,196.34158082,569.10561279
20220729,75.21850265,9.96455580,5.49594921,17.81035497,92.63581094,274.96567955,210.88448715,570.39615611
20220831,73.50289200,9.55546400,5.54857900,15.09400000,84.87000000,281.76000000,195.38000000,581.06000000
20220930,68.39370948,8.65678498,5.55574169,12.45281083,64.99794830,297.02503078,273.90233894,706.67829298
20221031,72.08357071,9.06174702,5.94764273,13.61408110,60.58099657,314.70647569,285.89872907,755.24510793
20221130,73.66543080,9.44247301,6.01866423,16.30975328,74.81688512,304.93446415,294.11141095,724.46029298
20221230,68.62666417,8.85261579,5.68024564,13.70148134,60.72567035,270.74817176,259.62872680,676.43915245
20230131,72.34072925,9.77599926,5.78651897,18.03470876,69.37136527,298.25533093,268.53133943,700.14769685
20230228,72.03244750,10.01967605,5.52367831,21.86269894,73.99943498,273.36849044,254.12939071,716.09379414
20230331,72.50778667,10.23446069,5.46339770,25.54206897,90.12413793,289.71954023,255.65977011,755.55862069
20230428,73.08312813,9.69132957,5.49025225,25.27001184,81.38603042,310.29050178,277.05127038,730.16118751
20230531,74.38427876,10.63433212,5.49522325,35.41514556,110.65243845,302.88308528,277.45951512,688.53318356
20230630,77.56039573,10.97241119,5.41004694,38.93060924,104.83158476,323.86342720,262.14798454,661.27369777
20230731,79.01578064,10.96370226,5.40104690,42.39227071,103.78299918,319.64075116,245.11476005,673.05633675
20230831,78.24150902,10.64653938,5.46266470,45.41313949,97.27640780,320.51895473,246.00662495,760.48030916
20230929,76.80867850,10.36881159,5.38672267,41.06003398,97.05493676,328.24240136,242.59958467,776.81706626
20231031,74.40361616,9.66701949,5.02117525,38.40286279,92.75826349,341.00197759,223.69337979,734.42885394
20231130,79.05901198,10.92981978,5.11909066,42.78657030,110.84072820,324.59061385,214.14326228,753.64559510
20231229,82.04640814,11.83408416,5.71420362,44.81628959,133.40271493,368.22624434,234.18099548,794.83257919
20240131,84.66586417,11.96595091,5.84620559,56.77493771,154.73839624,399.90772354,227.60911691,869.96401218
20240229,88.34230833,12.59021522,5.91507574,73.07592832,177.84038426,388.63846296,200.43414003,892.37945686
20240328,91.29691055,12.68546758,5.92827121,83.57783739,166.95032837,386.65248358,199.45425955,890.28766997
20240430,88.70187722,11.73606923,5.61749673,80.61392051,147.77010636,366.49561485,200.42918455,830.99458854
20240531,91.53901216,11.86470973,5.87231939,101.02561740,153.79653520,419.59085883,207.27976410,903.20678216
20240628,94.68303223,12.31357123,6.15063895,115.40401681,151.52732368,437.85147128,216.55301261,981.81223727
20240731,95.25811415,12.13634651,6.47813170,108.07166605,133.43184337,457.81307721,196.89693388,996.66605098
20240830,95.48614503,12.04779381,6.38132227,107.66663660,133.99476865,447.27157933,184.68476594,1068.53973122
20240930,96.27971597,12.08647374,6.17491872,108.46730975,146.55234012,415.39835656,173.13326188,938.94247946
20241031,97.08921154,12.26066072,6.19428506,121.99963242,132.39294247,437.40121301,159.89707774,770.26281933
20241129,104.61266237,13.46163227,6.37765764,130.89377012,129.87597046,443.22098087,152.08293884,710.30107934
20241231,103.58299163,13.27338724,6.01959380,129.26171913,116.26720570,387.62152276,147.19414766,685.65790740
20250131,107.19324449,13.97297027,6.32623208,115.52968344,111.56547676,444.22207255,138.48744347,647.53199269
20250228,106.23218327,13.42087888,6.30177409,119.98847373,95.91777927,460.84910191,134.95341466,671.15550860
20250331,97.73234304,11.84597134,5.70184836,100.21266759,94.99768840,448.28478964,126.52797041,586.43550624
20250430,93.76372197,11.54258067,5.44158973,95.77068496,85.59746769,447.99085554,106.46267476,526.47498461
20250530,99.63927507,12.41949819,5.23320663,119.17276656,97.65411412,389.84919305,114.46335656,432.38380810
20250630,100.55797099,12.88849317,5.24915614,134.80375427,121.07508532,379.86348123,107.15870307,447.95221843
20250731,104.29752053,13.29639175,5.66984012,155.39926612,154.03634457,399.15254237,111.82946007,476.55076009
20250829,105.07129010,13.13645308,5.84217018,149.40813176,139.50077200,335.40916109,113.41568022,498.11288386
20250930,107.67864577,13.47015416,6.05177668,158.91321012,137.79916532,333.56613576,119.30840644,478.89447236
20251031,111.61602735,14.76715683,6.75937251,175.25532283,221.67214817,368.33131383,133.52085858,564.13363337
20251128,111.82506052,13.94092772,7.32329414,153.03475705,188.07712260,374.90057064,157.43558707,674.55472938
20251231,110.96471489,13.77735319,7.07198213,158.72340426,182.26382979,385.83829787,149.77872340,656.91063830"""
STOCK_NAMES = ("Maailm", "Robootika ETF", "Biotehnoloogia ETF", "NVDA",
               "AMD", "VRTX", "BIIB", "REGN")
STOCK_GROUPS = (
    ("Robootika ETF", ("NVDA", "AMD"), D(".10"), D(".05")),
    ("Biotehnoloogia ETF", ("VRTX", "BIIB", "REGN"), D(".05"), D(".02")),
)


def aktsiavalik(history, index, model):
    date, prices = history[index]
    result = {}
    for fund, stocks, _, _ in STOCK_GROUPS:
        changes = {
            name: prices[name] / history[index - 3][1][name] - 1
            for name in (fund, *stocks)
        }
        if model:
            data = {"seisuga": date, "kolme_kuu_muutus": {n: str(v) for n, v in changes.items()}}
            pick, reason = vastus(
                model, "Vali ajalookatses üks instrument. Kasuta ainult esitatud tootlusi "
                "ning ära kasuta hilisemaid sündmusi.", data, (fund, *stocks),
            )
            if pick != fund:
                verdict, objection = vastus(
                    model, "Kontrolli ajalookatse aktsiaettepanekut. LUBA või OOTAB.",
                    {**data, "pakutud_ost": pick}, ("LUBA", OOTAB),
                )
                if verdict == OOTAB:
                    pick, reason = fund, objection
            print(f"  {date} {fund}: {pick} — {reason}")
        else:
            pick = max(changes, key=changes.get)
        result[fund] = pick
    return result


def tasakaalusta(units, prices, total):
    """Taasta 85/10/5 ning üksikaktsiate piirid pärast tehingutasusid."""
    values = {name: units[name] * prices[name] for name in STOCK_NAMES}
    net = total
    # Sihtsumma sõltub tasudest, tasud omakorda sihtsummast.
    # 0,5% tehingutasu juures koondub iteratsioon kiiresti.
    for _ in range(16):
        targets = {"Maailm": net * D(".85")}
        for fund, stocks, weight, cap in STOCK_GROUPS:
            kept = {name: min(values[name], net * cap) for name in stocks}
            stock_total = sum(kept.values())
            if stock_total > net * weight:
                kept = {name: value * net * weight / stock_total
                        for name, value in kept.items()}
            targets.update(kept)
            targets[fund] = net * weight - sum(kept.values())
        turnover = sum(abs(targets[name] - values[name]) for name in STOCK_NAMES)
        net = total - turnover * TASU
    units.update({name: targets[name] / prices[name] for name in STOCK_NAMES})
    return total - net


def aktsiakatse(months, model):
    history = []
    for row in STOCK_NAV.splitlines():
        date, *prices = row.split(",")
        history.append((date, dict(zip(STOCK_NAMES, map(D, prices), strict=True))))
    start = len(history) - months - 1
    if start < 4:
        raise ValueError("Aktsiakatse vajab enne esimest ostu kolme kuu hinnalugu.")
    print(f"Periood {history[start][0]}–{history[-1][0]} | {months} kuumakset")
    selections = {
        i: aktsiavalik(history, i - 1, model) for i in range(start, len(history))
    }
    variants = (
        ("Maailma ETF", False, False),
        ("85/10/5 ETF-id", False, False),
        ("85/10/5 MAI aktsiavalikuga", True, False),
        ("85/10/5 MAI aktsiavalikuga, iga aasta tasakaalus", True, True),
    )
    for name, use_stocks, rebalance in variants:
        units = dict.fromkeys(STOCK_NAMES, D(0))
        previous = ALG
        index = peak = D(1)
        drawdown = D(0)
        fees = D(0)
        rebalance_fees = D(0)
        stock_buys = dict.fromkeys(STOCK_NAMES[3:], 0)
        stock_peaks = dict.fromkeys(STOCK_NAMES[3:], D(0))
        for i in range(start, len(history)):
            date, prices = history[i]
            amount = ALG if i == start else MAKSE
            pre = sum(units[n] * prices[n] for n in STOCK_NAMES)
            fee = amount * TASU / (1 + TASU)
            available = amount - fee
            post = pre + available
            if i != start:
                index *= pre / previous
            index *= post / (pre + amount)
            allocations = {"Maailm": available}
            if name != "Maailma ETF":
                allocations["Maailm"] *= D(".85")
                for fund, _, weight, cap in STOCK_GROUPS:
                    budget = available * weight
                    pick = selections[i][fund] if use_stocks else fund
                    if pick != fund:
                        space = max(D(0), cap * post - units[pick] * prices[pick])
                        spent = min(budget, space)
                        allocations[pick] = spent
                        stock_buys[pick] += spent > 0
                        budget -= spent
                    allocations[fund] = budget
            for asset, cash in allocations.items():
                units[asset] += cash / prices[asset]
            if rebalance and date[4:6] == "12" and i != start:
                charge = tasakaalusta(units, prices, post)
                rebalance_fees += charge
                index *= (post - charge) / post
                post -= charge
            for ticker in stock_peaks:
                stock_peaks[ticker] = max(stock_peaks[ticker], units[ticker] * prices[ticker] / post)
            previous = post
            fees += fee
            peak = max(peak, index)
            drawdown = max(drawdown, 1 - index / peak)
        print(f"{name}: {previous:.2f} € | ostutasud {fees:.2f} € | "
              f"tootlus {index-1:.2%} | suurim kuulõpu langus {drawdown:.2%}")
        if rebalance:
            print(f"  Tasakaalustamise ostu- ja müügitasud: {rebalance_fees:.2f} €")
        if use_stocks:
            print("  Suurim osakaal: " + ", ".join(f"{n} {w:.2%}" for n, w in stock_peaks.items()))
            print("  Aktsiaostude arv: " + ", ".join(f"{n} {count}" for n, count in stock_buys.items()))


DEMO_URL = "https://demo.trading212.com/api/v0/equity"
WORLD_ISIN = "IE00B4L5Y983"


def demo_request(path, order=None, *, key_only=False):
    key = os.getenv("T212_DEMO_KEY", "").strip()
    if not key:
        raise ValueError("Trading 212 demovõti puudub.")
    authorization = key
    if not key_only:
        secret = os.getenv("T212_DEMO_SECRET", "").strip()
        if not secret:
            raise ValueError("Basic-režiimis on vaja ka T212_DEMO_SECRET väärtust.")
        token = b64encode(f"{key}:{secret}".encode()).decode()
        authorization = f"Basic {token}"
    body = None
    if order is not None:
        body = json.dumps(order, separators=(",", ":")).encode()
    req = Request(DEMO_URL + path, data=body, headers={
        "Authorization": authorization, "Content-Type": "application/json",
        "Accept": "application/json",
    })
    try:
        # Redirects must never forward credentials to another host.
        with build_opener(NoRedirect()).open(req, timeout=20) as response:
            return json.load(response, parse_float=D)
    except HTTPError as exc:
        method = req.get_method()
        message = f"Trading 212 demo tagastas HTTP {exc.code} ({method} {req.full_url})."
        ray = (exc.headers.get("CF-Ray") or "").strip() if exc.headers else ""
        if re.fullmatch(r"[0-9a-fA-F]{16,32}(?:-[A-Z]{3})?", ray):
            message += f" CF-Ray: {ray}."
        if order is not None:
            message += " Kontrolli enne kordamist äpist korralduse seisu."
        raise ValueError(message) from None
    except (OSError, ValueError):
        message = "Trading 212 demo vastust ei õnnestunud lugeda."
        if order is not None:
            message += " Korraldus võis kohale jõuda. Kontrolli äppi enne kordamist."
        raise ValueError(message) from None


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def demo(args):
    request = partial(demo_request, key_only=args.demo_key_only)
    account = request("/account/summary")
    currency = account["currency"]
    cash = D(str(account["cash"]["availableToTrade"]))
    print(f"Trading 212 DEMO | vaba raha {cash:.2f} {currency}")
    if args.demo == "konto":
        positions = request("/positions")
        if not positions:
            print("Avatud positsioone pole.")
        for position in positions:
            print(f"  {position['instrument']['ticker']}: {position['quantity']} osakut")
        return
    if currency != "EUR":
        raise ValueError("Eelvaate jaoks peab demokonto valuuta olema EUR.")
    instruments = request("/metadata/instruments")
    matches = [i for i in instruments if i["isin"] == WORLD_ISIN
               and i["currencyCode"] == "EUR" and i["type"] == "ETF"]
    if args.ticker:
        matches = [i for i in matches if i["ticker"] == args.ticker]
    if not matches:
        raise ValueError("Demokonto valikust ei leitud sobivat maailma ETF-i.")
    if args.demo == "fondid":
        for i in matches:
            print(f"  {i['ticker']} | {i['name']} | {i['isin']}")
        return
    if len(matches) != 1:
        raise ValueError("Vali käsu --demo fondid väljundist täpne --ticker.")
    price = args.limit
    if price is None or not price.is_finite() or price <= 0:
        raise ValueError("Sisesta positiivne osaku limiithind eurodes valikuga --limit.")
    budget = D("425") if args.makse == "algus" else D("42.50")
    if cash < budget:
        raise ValueError("Demokontol ei ole selleks ostuks piisavalt vaba raha.")
    quantity = (budget / price).quantize(D("0.0001"), rounding=ROUND_DOWN)
    if quantity <= 0:
        raise ValueError("Ostusumma on valitud limiithinna jaoks liiga väike.")
    ticker = matches[0]["ticker"]
    print(f"DEMO eelvaade | OSTA {ticker} | {quantity} osakut | "
          f"limiit {price:f} €/osak | tehingu väärtus kuni {quantity * price:.2f} €")
    if args.dry_run or not args.saada_demo:
        return
    if any(row["ticker"] == ticker for row in request("/orders")):
        raise ValueError("Sellel fondil on juba ootel korraldus. Kontrolli seda äpis.")
    if input("Demokorralduse saatmiseks kirjuta DEMO OSTA: ").strip() != "DEMO OSTA":
        print("Demokorraldus jäi saatmata.")
        return
    # JSON encoder uses numbers. The preview quantity is rounded down.
    result = request("/orders/limit", {
        "ticker": ticker, "quantity": float(quantity),
        "limitPrice": float(price), "timeValidity": "DAY",
    })
    print(f"Demokorralduse ID: {result.get('id')} | seis: {result.get('status')}")


def ibkr_konto_lukk(kaust):
    """Hoia tagastatud fail avatuna kuni kontoga seotud toimingud lõpevad."""
    kaust.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(kaust / "korraldused.lock", os.O_CREAT | os.O_RDWR, 0o600)
    fail = os.fdopen(fd, "r+b", buffering=0)
    try:
        # Windows lubab lukustada ka faili lõpust edasi ulatuva vahemiku.
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(fail.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fail.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        fail.close()
        raise ValueError("Konto korralduste lukku ei saanud. Kontrolli teisi MAI käivitusi.") from exc
    return fail


def ibkr_taasta_korraldus(app, ootel):
    kirje = json.loads(ootel.read_text(encoding="utf-8"))
    viide = kirje.get("viide") if isinstance(kirje, dict) else None
    if not isinstance(viide, str) or not re.fullmatch(r"MAI-[0-9a-f]{16}", viide):
        raise ValueError("Ootel korralduse viide on vigane. Kontrolli kirjet ja TWS-i.")
    try:
        kogus, limiit = D(kirje["kogus"]), D(kirje["limiit_usd"])
        tahis = kirje["tahis"]
        if not isinstance(tahis, str) or not tahis or not (
            kogus.is_finite() and limiit.is_finite() and kogus > 0 and limiit > 0
        ):
            raise ValueError
    except (KeyError, TypeError, InvalidOperation, ValueError) as exc:
        raise ValueError(f"Ootel korralduse {viide} andmed on vigased.") from exc

    app.eelmine_korraldus = (viide, tahis, kogus, limiit)
    app.reqAllOpenOrders()
    if not app.avatud.wait(10):
        raise ValueError(f"TWS ei lõpetanud avatud korralduste päringut. Viide {viide}.")
    if not app.leitud_olek and not app.vastuolu:
        app.reqCompletedOrders(False)
        if not app.lopetatud.wait(10):
            raise ValueError(f"TWS ei lõpetanud lõpetatud korralduste päringut. Viide {viide}.")
    if app.vastuolu:
        raise ValueError(f"TWS-i korraldus {viide} ei vasta salvestatud kirjele.")
    if app.leitud_olek not in ("Filled", "Cancelled", "ApiCancelled"):
        raise ValueError(f"Eelmine korraldus {viide}: "
                         f"{app.leitud_olek or 'olek teadmata'}. Kontrolli TWS-ist.")
    ootel.replace(ootel.with_name(f"{viide}.json"))
    print(f"Eelmine korraldus {viide}: {app.leitud_olek}. "
          "See käivitus kontrollis eelmist korraldust.")


def ibkr_tasuhinnang(state):
    valuuta = getattr(state, "commissionAndFeesCurrency", None) or getattr(state, "commissionCurrency", "")
    hinnangud = {}
    if valuuta:
        for nimi, valikud in (
            ("Hinnanguline komisjon ja tasud", ("commissionAndFees", "commission")),
            ("Minimaalne hinnang", ("minCommissionAndFees", "minCommission")),
            ("Maksimaalne hinnang", ("maxCommissionAndFees", "maxCommission")),
        ):
            for tunnus in valikud:
                summa = getattr(state, tunnus, None)
                if isinstance(summa, (float, int)) and 0 <= summa < 1e100:
                    hinnangud[nimi] = D(str(summa))
                    break
    return valuuta, hinnangud


def ibkr_konto(*, otsi_etf=False, whatif=None, live=False, tahis="NVDA",
                naita_positsioone=False, ostueelarve=None, hinnapilt=False, fx_puhver=D(0),
                dry_run=False, kontrolli_ootel=False):
    """Loe TWS-ist andmeid või küsi aktsia ostukorralduse eelvaadet."""
    from threading import Event, Thread
    from time import monotonic
    from uuid import uuid4

    try:
        from ibapi.client import EClient
        from ibapi.contract import Contract
        from ibapi.order import Order
        from ibapi.wrapper import EWrapper
    except ImportError as exc:
        raise ValueError("Paigalda IBKR-i ametliku TWS API Python pakett.") from exc

    tags = {"NetLiquidation": "Netoväärtus", "TotalCashValue": "Rahajääk"}

    class Konto(EWrapper, EClient):
        def __init__(self):
            EWrapper.__init__(self)
            EClient.__init__(self, self)
            self.ready = Event()
            self.done = Event()
            self.rows = {}
            self.positions = {}
            self.contracts = {}
            self.lookup_error = None
            self.order_id = None
            self.order_state = None
            self.order_error = None
            self.accounts_ready = Event()
            self.accounts = []
            self.sent_id = None
            self.sent_status = None
            self.eelmine_korraldus = None
            self.eelmine_konto = None
            self.vastuolu = False
            self.leitud_olek = None
            self.lopetatud = Event()
            self.avatud = Event()
            self.ask_ready = Event()
            self.ask = None
            self.ask_at = None
            self.ask_error = None

        def marketDataType(self, reqId, marketDataType):
            if reqId == 9003 and marketDataType != 1:
                self.ask_error = "TWS tagastas viitega või külmutatud turuandmed."
                self.ask_ready.set()

        def tickPrice(self, reqId, tickType, price, attrib):
            if reqId == 9003 and tickType == 67:
                self.ask_error = "TWS tagastas viitega Ask-hinna."
                self.ask_ready.set()
            if reqId == 9003 and tickType == 2 and 0 < price < 1e100 and self.ask is None:
                self.ask = D(str(price))
                self.ask_at = monotonic()
                self.ask_ready.set()

        def tickSnapshotEnd(self, reqId):
            if reqId == 9003 and hinnapilt:
                self.ask_ready.set()

        def nextValidId(self, orderId):
            self.order_id = orderId
            self.ready.set()

        def managedAccounts(self, accountsList):
            self.accounts = [name for name in accountsList.split(",") if name]
            self.accounts_ready.set()

        def openOrderEnd(self):
            self.avatud.set()

        def kontrolli_eelmist(self, contract, order, orderState):
            if self.eelmine_korraldus is None or order.orderRef != self.eelmine_korraldus[0]:
                return
            try:
                tegelik = (order.orderRef, contract.symbol, D(str(order.totalQuantity)),
                           D(str(order.lmtPrice)))
                vastab = (tegelik == self.eelmine_korraldus
                          and order.account == self.eelmine_konto
                          and contract.secType == "STK" and contract.currency == "USD"
                          and order.action == "BUY" and order.orderType == "LMT"
                          and order.tif == "DAY")
            except (AttributeError, InvalidOperation):
                vastab = False
            if not vastab or (self.leitud_olek and self.leitud_olek != orderState.status):
                self.vastuolu = True
                return
            self.leitud_olek = orderState.status

        def completedOrder(self, contract, order, orderState):
            self.kontrolli_eelmist(contract, order, orderState)

        def completedOrdersEnd(self):
            self.lopetatud.set()

        def openOrder(self, orderId, contract, order, orderState):
            self.kontrolli_eelmist(contract, order, orderState)
            if (whatif is not None and self.sent_id is None and orderId == self.order_id
                    and not self.done.is_set()):
                self.order_state = orderState
                _, hinnangud = ibkr_tasuhinnang(orderState)
                if ("Hinnanguline komisjon ja tasud" in hinnangud
                        or "Maksimaalne hinnang" in hinnangud):
                    self.done.set()

        def orderStatus(self, orderId, status, filled, remaining, avgFillPrice,
                        permId, parentId, lastFillPrice, clientId, whyHeld, mktCapPrice):
            if orderId == self.sent_id and self.sent_id is not None:
                self.sent_status = (status, filled, remaining)
                if status in ("PreSubmitted", "Submitted", "Filled", "Cancelled",
                              "ApiCancelled", "Inactive"):
                    self.done.set()

        def accountSummary(self, reqId, account, tag, value, currency):
            if reqId == 9001 and tag in tags:
                self.rows.setdefault(account, {})[tag] = (value, currency)

        def accountSummaryEnd(self, reqId):
            if reqId == 9001:
                self.done.set()

        def position(self, account, contract, position, avgCost):
            positions = self.positions.setdefault(account, {})
            if position:
                positions[contract.conId] = (contract.localSymbol or contract.symbol,
                                             position, avgCost, contract.currency)
            else:
                positions.pop(contract.conId, None)

        def positionEnd(self):
            self.done.set()

        def contractDetails(self, reqId, details):
            if reqId != 9002:
                return
            contract = details.contract
            if contract.currency != "EUR":
                return
            isins = {item.value for item in (details.secIdList or [])
                     if item.tag.upper() == "ISIN"}
            if isins and WORLD_ISIN not in isins:
                return
            self.contracts[contract.conId] = details

        def contractDetailsEnd(self, reqId):
            if reqId == 9002:
                self.done.set()

        def error(self, reqId, *args):
            # Uus API lisab enne veakoodi ajatembli, vanem API ei lisa.
            index = int(len(args) >= 3 and isinstance(args[1], int))
            if len(args) >= index + 2:
                code, message = args[index:index + 2]
                if reqId == 9003 and code in (200, 321, 322, 354, 2186, 10167, 10168, 10186, 10197):
                    self.ask_error = f"TWS {code}: {message}"
                    self.ask_ready.set()
                if reqId == 9002 and code in (200, 321, 322, 354):
                    self.lookup_error = code
                    self.done.set()
                if whatif is not None and reqId in (self.order_id, self.sent_id) and code != 399:
                    self.order_error = f"TWS {code}: {message}"
                    self.done.set()
                if code not in (2104, 2106, 2158):
                    print(f"TWS {code}: {message}")

    app = Konto()
    port = 7496 if live else 7497
    lukk = None
    try:
        app.connect("127.0.0.1", port, clientId=17)
        Thread(target=app.run, daemon=True).start()
        if not app.ready.wait(10):
            raise ValueError(f"TWS API ei vastanud. Kontrolli TWS-i režiimi ja porti {port}.")
        if kontrolli_ootel or ostueelarve is not None:
            if not app.accounts_ready.wait(10) or len(app.accounts) != 1:
                raise ValueError("Toiming vajab TWS-is üht tuvastatud kontot.")
            konto = app.accounts[0]
            if live == konto.startswith("DU"):
                raise ValueError("TWS-i konto ei vasta valitud LIVE/PAPER režiimile.")
            if kontrolli_ootel or not dry_run:
                from hashlib import sha256
                konto_voti = sha256(konto.encode()).hexdigest()[:20]
                logikaust = Path.home() / ".mai" / konto_voti
                lukk = ibkr_konto_lukk(logikaust)
                ootel = logikaust / "ootel.json"
                if ootel.exists():
                    app.eelmine_konto = konto
                    ibkr_taasta_korraldus(app, ootel)
                    return
            if kontrolli_ootel:
                print("MAI ootel korralduse kirje puudub.")
                return
        if whatif is not None:
            kogus, limiit = whatif
            instrument = Contract()
            instrument.symbol = tahis
            instrument.secType = "STK"
            instrument.exchange = "SMART"
            instrument.currency = "USD"
            if limiit is None:
                if hinnapilt:
                    if (not live or not app.accounts_ready.wait(10)
                            or len(app.accounts) != 1 or app.accounts[0].startswith("DU")):
                        raise ValueError("Tasuline hinnapäring vajab üht tuvastatud LIVE-kontot.")
                    print(f"IBKR ühekordne hinnapäring | {tahis} | võimalik tasu 0.01 USD")
                app.reqMarketDataType(1)
                app.reqMktData(9003, instrument, "", hinnapilt, hinnapilt, [])
                try:
                    app.ask_ready.wait(15)
                finally:
                    if not hinnapilt:
                        app.cancelMktData(9003)
                if app.ask_error or app.ask is None:
                    detail = app.ask_error or "TWS ei tagastanud reaalajas Ask-hinda."
                    raise ValueError(f"{detail} Kontrolli turuandmete õigusi või sisesta limiit käsitsi.")
                limiit = app.ask.quantize(D("0.01"), rounding=ROUND_CEILING)
                print(f"TWS Ask: {app.ask} USD | ostu limiit: {limiit} USD")
            order = Order()
            order.action = "BUY"
            order.orderType = "LMT"
            order.tif = "DAY"
            order.totalQuantity = int(kogus) if kogus == int(kogus) else kogus
            order.lmtPrice = float(limiit)
            order.whatIf = True
            if ostueelarve is not None:
                order.account = konto
            eelvaate_algus = app.ask_at if app.ask_at is not None else monotonic()
            print(f"TWS API WhatIf | port {port} | {tahis} BUY {kogus} @ {limiit} USD")
            app.placeOrder(app.order_id, instrument, order)
            app.done.wait(20)
            if app.order_error:
                raise ValueError(app.order_error)
            state = app.order_state
            if state is None:
                raise ValueError("TWS ei tagastanud eelvaadet 20 sekundi jooksul.")
            print(f"Eelvaate olek: {state.status or '-'}")
            valuuta, hinnangud = ibkr_tasuhinnang(state)
            for nimi, summa in hinnangud.items():
                print(f"{nimi}: {summa:.2f} {valuuta}")
            tasud = [summa for nimi, summa in hinnangud.items() if nimi != "Minimaalne hinnang"]
            if state.warningText:
                print(f"TWS teade: {state.warningText}")
            if not valuuta:
                print("Tasuhinnang puudub: IBKR ei tagastanud tasu valuutat.")
            if ostueelarve is None:
                return
            if state.status not in ("PreSubmitted", "Submitted") or valuuta != "USD" or not tasud:
                raise ValueError("Eelvaade ei andnud kinnitatavat USD tasuhinnangut. Korraldust ei saadetud.")
            kokku = kogus * limiit + max(tasud) + fx_puhver
            if kokku > ostueelarve:
                raise ValueError(f"Hinnanguline kulu {kokku:.2f} USD ületab eelarvet {ostueelarve:.2f} USD.")
            keskkond = "LIVE" if live else "PAPER"
            print(f"Ostuettepanek | {keskkond} | konto …{order.account[-4:]} | "
                  f"{kogus} × {tahis} | limiit {limiit:.2f} USD | "
                  f"kokku hinnanguliselt {kokku:.2f} USD | FX-puhver {fx_puhver:.2f} USD")
            if dry_run:
                print("Kuivkäivitus. Korraldus jäi saatmata.")
                return
            if not sys.stdin.isatty():
                raise ValueError("Korralduse kinnitamiseks käivita käsk interaktiivses terminalis.")
            kinnitus = f"OSTA {keskkond} {tahis} {int(kogus)} {limiit:.2f}"
            try:
                vastus = input(f"Korralduse saatmiseks sisesta {kinnitus}\n> ")
            except (EOFError, KeyboardInterrupt):
                vastus = ""
            if vastus.strip() != kinnitus or monotonic() - eelvaate_algus > 120:
                print("Korraldust ei saadetud. Kinnitust ei antud või eelvaade aegus.")
                return
            if not app.isConnected():
                raise ValueError("TWS-i ühendus katkes. Korraldust ei saadetud.")
            eelvaate_id = app.order_id
            app.ready.clear()
            app.reqIds(-1)
            if not app.ready.wait(10):
                raise ValueError("TWS ei andnud uut korralduse ID-d. Korraldust ei saadetud.")
            app.done.clear()
            app.order_error = None
            app.sent_id = max(app.order_id, eelvaate_id + 1)
            order.whatIf = False
            order.transmit = True
            order.orderRef = "MAI-" + uuid4().hex[:16]
            if monotonic() - eelvaate_algus > 120:
                raise ValueError("Eelvaade aegus enne saatmist.")
            try:
                with ootel.open("x", encoding="utf-8") as fail:
                    json.dump({"viide": order.orderRef, "tws_id": app.sent_id,
                               "tahis": tahis, "kogus": str(kogus),
                               "limiit_usd": str(limiit)}, fail)
                    fail.flush()
                    os.fsync(fail.fileno())
            except FileExistsError as exc:
                raise ValueError("Teine MAI käivitus salvestas juba ootel korralduse.") from exc
            print(f"Korralduse viide {order.orderRef} | TWS ID {app.sent_id}", flush=True)
            try:
                app.placeOrder(app.sent_id, instrument, order)
            except (OSError, RuntimeError) as exc:
                raise ValueError("Saatmise tulemus on teadmata. Kontrolli TWS-i korraldusi viite järgi.") from exc
            if not app.done.wait(20):
                raise ValueError("TWS ei kinnitanud olekut. Kontrolli TWS-i korraldusi viite järgi enne uut katset.")
            if app.order_error:
                raise ValueError(f"{app.order_error}. Kontrolli lõppolekut TWS-is korralduse viite järgi.")
            status, filled, remaining = app.sent_status
            print(f"TWS olek: {status} | täidetud {filled} | täitmata {remaining}")
            return
        if otsi_etf:
            query = Contract()
            query.secIdType = "ISIN"
            query.secId = WORLD_ISIN
            query.secType = "STK"
            query.exchange = "SMART"
            query.currency = "EUR"
            app.reqContractDetails(9002, query)
            if not app.done.wait(15):
                raise ValueError("TWS ei lõpetanud fondiotsingut 15 sekundi jooksul.")
            if app.lookup_error:
                raise ValueError(f"Fondiotsing ebaõnnestus, TWS veakood {app.lookup_error}.")
            if not app.contracts:
                raise ValueError(f"TWS ei tagastanud ISIN-ile {WORLD_ISIN} ühtegi EUR-noteeringut.")
            print(f"IBKR TWS | ISIN {WORLD_ISIN} | EUR")
            for details in app.contracts.values():
                contract = details.contract
                print(f"  {contract.localSymbol or contract.symbol} | "
                      f"{details.longName} | põhibörs {contract.primaryExchange or '-'} | "
                      f"suunamine {contract.exchange or '-'} | conId {contract.conId}")
            return

        app.reqAccountSummary(9001, "All", ",".join(tags))
        try:
            if not app.done.wait(15):
                raise ValueError("TWS ei saatnud konto kokkuvõtet 15 sekundi jooksul.")
        finally:
            app.cancelAccountSummary(9001)
        if naita_positsioone:
            app.done.clear()
            app.reqPositions()
            try:
                if not app.done.wait(15):
                    raise ValueError("TWS ei lõpetanud positsioonide päringut 15 sekundi jooksul.")
            finally:
                app.cancelPositions()
    finally:
        try:
            app.disconnect()
        finally:
            if lukk is not None:
                lukk.close()

    if not app.rows or any(not tags.keys() <= row.keys() for row in app.rows.values()):
        raise ValueError("TWS ei tagastanud mõlemat küsitud kontonäitajat.")
    for i, (account, row) in enumerate(app.rows.items(), start=1):
        print(f"IBKR TWS | konto {i}")
        for tag, name in tags.items():
            value, currency = row[tag]
            print(f"  {name}: {value} {currency}")
        if naita_positsioone:
            positions = app.positions.get(account, {})
            if not positions:
                print("  Avatud positsioonid puuduvad.")
            for symbol, quantity, avg_cost, currency in sorted(positions.values()):
                print(f"  {symbol}: {quantity} | IBKR-i keskmine soetusmaksumus "
                      f"{avg_cost:.2f} {currency} ühiku kohta")


AI_AKTSIAD = ("NVDA", "MSFT", "VRT", "NOW")
AI_NAIDISHINNAD = tuple(map(D, ("169.00", "507.37", "190.55", "94.49")))
AI_NAIDISTASUD = tuple(map(D, ("1.00", "1.00", "1.00", "0.95")))
AI_NAIDISKURSS = D("1.10559")
AI_KUUMAKSE = D("50")


def ibkr_ostuplaan(eelarve, kurss, hinnad, tasud, valuutakulu):
    eelarve_usd = (eelarve - valuutakulu) * kurss
    kulud = tuple(hind + tasu for hind, tasu in zip(hinnad, tasud, strict=True))
    valik = ()
    for kogus in range(len(AI_AKTSIAD), 0, -1):
        variandid = combinations(range(len(AI_AKTSIAD)), kogus)
        soodsaim = min(variandid, key=lambda rida: sum(kulud[i] for i in rida))
        if sum(kulud[i] for i in soodsaim) <= eelarve_usd:
            valik = soodsaim
            break

    kulu_usd = sum((kulud[i] for i in valik), D(0))
    kulu_eur = kulu_usd / kurss + (valuutakulu if valik else 0)
    jaak = eelarve - kulu_eur
    print("IBKR | AI täisaktsiate algostu eelvaade | korraldusi ei saadeta")
    print(f"Eelarve {eelarve:.2f} EUR | 1 EUR = {kurss} USD | "
          f"valuutakuluks arvestatud {valuutakulu:.2f} EUR")
    print("Tähis   Kogus    Hind USD    Tasu USD    Kokku USD")
    for i, tahis in enumerate(AI_AKTSIAD):
        kogus = int(i in valik)
        print(f"{tahis:5} {kogus:7} {hinnad[i]:11.2f} {tasud[i] * kogus:11.2f} "
              f"{kulud[i] * kogus:12.2f}")
    print(f"Tehingud kokku {kulu_usd:.2f} USD | kogukulu {kulu_eur:.2f} EUR | "
          f"raha alles {jaak:.2f} EUR")

    for i, tahis in enumerate(AI_AKTSIAD):
        if i not in valik:
            puudub = max(D(0), kulud[i] / kurss + valuutakulu - jaak)
            kuud = (puudub / AI_KUUMAKSE).to_integral_value(rounding="ROUND_CEILING")
            print(f"{tahis}: järgmise üksikostuni {kuud} × {AI_KUUMAKSE:.0f} EUR kuumakset "
                  "samadel hindadel, kui vahepeal muid oste ei tee.")


def kasurea_arv(tekst):
    """Loe käsurealt arv kümnendpunkti või kümnendkomaga."""
    try:
        arv = D(tekst.strip().replace(",", "."))
    except InvalidOperation as exc:
        raise argparse.ArgumentTypeError("Sisesta arv, näiteks 94.61 või 94,61.") from exc
    if not arv.is_finite():
        raise argparse.ArgumentTypeError("Sisesta lõplik arv, näiteks 94.61.")
    return arv


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="MAI näidisportfell ajalooliste ETF-i andmetega")
    parser.add_argument("--model", help="OpenAI API mudeli ID; vaikimisi reeglipõhine katse")
    parser.add_argument("--months", type=int)
    parser.add_argument("--stocks", action="store_true", help="Võrdle 85/10/5 jaotust üksikaktsiatega")
    broker = parser.add_mutually_exclusive_group()
    broker.add_argument("--demo", choices=("konto", "fondid", "ost"))
    broker.add_argument("--ibkr-etf", action="store_true", help="Otsi maailma ETF-i EUR-noteeringuid ISIN-i järgi")
    broker.add_argument("--ibkr-ootel", action="store_true",
                        help="Kontrolli MAI ootel korralduse olekut TWS-is")
    broker.add_argument("--ibkr-konto", action="store_true", help="Loe konto seisu kohalikust TWS-ist pordil 7497")
    broker.add_argument("--ibkr-ostuplaan", action="store_true", help="Arvuta AI täisaktsiate algostu eelvaade sisendhindadega")
    broker.add_argument("--ibkr-whatif", nargs=2, metavar=("KOGUS", "LIMIIT_USD_ASK_VÕI_SNAPSHOT"),
                        help="Küsi WhatIf-eelvaadet. ASK kasutab hinnavoogu, SNAPSHOT tasulist ühekordset päringut.")
    parser.add_argument("--ibkr-ticker", help="WhatIf-eelvaate USA aktsia tähis, vaikimisi NVDA")
    parser.add_argument("--ibkr-osta", type=kasurea_arv, metavar="EELARVE_USD",
                        help="Küsi pärast eelvaadet kinnitust täisaktsia ostu saatmiseks")
    parser.add_argument("--ibkr-fx-puhver", type=kasurea_arv, metavar="USD",
                        help="Ostueelarvesse lisatav valuutavahetuse hinnang USD-des")
    parser.add_argument("--ibkr-live", action="store_true", help="Kasuta konto ülevaateks või WhatIf-eelvaateks LIVE-porti 7496")
    parser.add_argument("--eelarve", type=kasurea_arv, help="Ostuplaani eelarve eurodes, vaikimisi 500")
    parser.add_argument("--eur-usd", type=kasurea_arv, help="USD ühe euro kohta")
    parser.add_argument("--hinnad-usd", nargs=4, type=kasurea_arv, metavar="HIND", help="Hinnad järjekorras NVDA MSFT VRT NOW")
    parser.add_argument("--tasud-usd", nargs=4, type=kasurea_arv, metavar="TASU", help="Tasud samas järjekorras")
    parser.add_argument("--valuutakulu", type=kasurea_arv, help="Valuutavahetuseks arvestatav summa eurodes")
    parser.add_argument("--ticker", help="Trading 212 demokonto instrumendi tunnus")
    parser.add_argument("--limit", type=kasurea_arv, help="Ostu limiithind eurodes osaku kohta")
    parser.add_argument("--makse", choices=("algus", "kuu"), default="kuu")
    parser.add_argument("--saada-demo", action="store_true", help="Küsi kinnitust demokorralduse saatmiseks")
    parser.add_argument("--demo-key-only", action="store_true", help="Saada Practice API-võti otse Authorization päises")
    parser.add_argument("--dry-run", action="store_true",
                        help="Kuva ostu eelvaade korraldust saatmata")
    args = parser.parse_args()
    if args.dry_run and args.ibkr_osta is None and args.demo != "ost":
        parser.error("--dry-run vajab valikut --ibkr-osta või --demo ost.")
    if args.ibkr_fx_puhver is not None and (args.ibkr_osta is None or args.ibkr_fx_puhver < 0):
        parser.error("--ibkr-fx-puhver vajab ostueelarvet ja mittenegatiivset summat.")
    if args.ibkr_osta is not None and (args.ibkr_whatif is None or args.ibkr_ticker is None):
        parser.error("--ibkr-osta vajab valikuid --ibkr-whatif ja --ibkr-ticker.")
    if args.ibkr_ticker is not None and args.ibkr_whatif is None:
        parser.error("--ibkr-ticker vajab valikut --ibkr-whatif.")
    if args.ibkr_live and not (args.ibkr_whatif or args.ibkr_konto or args.ibkr_ootel):
        parser.error("--ibkr-live vajab valikut --ibkr-konto, --ibkr-ootel või --ibkr-whatif.")
    if args.ibkr_whatif is not None:
        tahis = (args.ibkr_ticker if args.ibkr_ticker is not None else "NVDA").strip().upper()
        if not re.fullmatch(r"[A-Z][A-Z0-9. -]{0,11}", tahis):
            parser.error("Sisesta USA aktsia tähis, näiteks NOW.")
        koguse_sisend, limiidi_sisend = args.ibkr_whatif
        hinnapilt = limiidi_sisend.upper() == "SNAPSHOT"
        if hinnapilt and not args.ibkr_live:
            parser.error("SNAPSHOT vajab valikut --ibkr-live.")
        try:
            kogus = kasurea_arv(koguse_sisend)
            limiit = None if limiidi_sisend.upper() in ("ASK", "SNAPSHOT") else kasurea_arv(limiidi_sisend)
        except argparse.ArgumentTypeError as exc:
            parser.error(f"--ibkr-whatif: {exc}")
        if kogus <= 0 or (limiit is not None and limiit <= 0):
            parser.error("Kogus ja limiit peavad olema lõplikud positiivsed arvud.")
        if args.ibkr_osta is not None:
            if not args.ibkr_osta.is_finite() or args.ibkr_osta <= 0:
                parser.error("Ostueelarve USD-s peab olema lõplik positiivne arv.")
            if kogus != kogus.to_integral_value() or (limiit is not None and limiit != limiit.quantize(D("0.01"))):
                parser.error("Ostuks sisesta täisaktsiate kogus ja limiit sendi täpsusega.")
        try:
            ibkr_konto(whatif=(kogus, limiit), live=args.ibkr_live, tahis=tahis,
                       ostueelarve=args.ibkr_osta, hinnapilt=hinnapilt,
                       fx_puhver=args.ibkr_fx_puhver or D(0), dry_run=args.dry_run)
        except (ValueError, OSError) as exc:
            parser.exit(1, f"IBKR eelvaade: {exc}\n")
        raise SystemExit(0)
    plaani_sisendid = (args.eelarve, args.eur_usd, args.hinnad_usd, args.tasud_usd, args.valuutakulu)
    if not args.ibkr_ostuplaan and any(v is not None for v in plaani_sisendid):
        parser.error("Ostuplaani sisendid vajavad valikut --ibkr-ostuplaan.")
    if args.demo_key_only and not args.demo:
        parser.error("--demo-key-only vajab valikut --demo.")
    if args.saada_demo and args.demo != "ost":
        parser.error("--saada-demo vajab valikut --demo ost.")
    if args.ibkr_ostuplaan:
        eelarve = args.eelarve if args.eelarve is not None else D("500")
        kurss = args.eur_usd if args.eur_usd is not None else AI_NAIDISKURSS
        hinnad = args.hinnad_usd or AI_NAIDISHINNAD
        tasud = args.tasud_usd or AI_NAIDISTASUD
        valuutakulu = args.valuutakulu if args.valuutakulu is not None else D(0)
        if any(not v.is_finite() or v <= 0 for v in (eelarve, kurss, *hinnad)):
            parser.error("Eelarve, kurss ja hinnad peavad olema lõplikud positiivsed arvud.")
        if any(not v.is_finite() or v < 0 for v in (*tasud, valuutakulu)) or valuutakulu > eelarve:
            parser.error("Tasud peavad olema lõplikud ja mittenegatiivsed. Valuutakulu peab mahtuma eelarvesse.")
        if args.hinnad_usd is None or args.tasud_usd is None or args.eur_usd is None:
            print("Puuduvad hinnad, tasud või kurss täidetakse varasema demokatse näidisväärtustega.")
        ibkr_ostuplaan(eelarve, kurss, hinnad, tasud, valuutakulu)
        raise SystemExit(0)
    if args.ibkr_konto or args.ibkr_etf or args.ibkr_ootel:
        try:
            ibkr_konto(otsi_etf=args.ibkr_etf, live=args.ibkr_live,
                       naita_positsioone=args.ibkr_live and args.ibkr_konto,
                       kontrolli_ootel=args.ibkr_ootel)
        except (ValueError, OSError) as exc:
            parser.exit(1, f"IBKR viga: {exc}\n")
        raise SystemExit(0)
    if args.demo:
        try:
            if not os.getenv("T212_DEMO_KEY", "").strip():
                os.environ["T212_DEMO_KEY"] = getpass("Practice API Key: ").strip()
            if not args.demo_key_only and not os.getenv("T212_DEMO_SECRET", "").strip():
                os.environ["T212_DEMO_SECRET"] = getpass("Practice API Secret Key: ").strip()
            demo(args)
        except (ValueError, KeyError, TypeError, EOFError) as exc:
            parser.exit(1, f"Demo viga: {exc}\n")
        raise SystemExit(0)
    max_months = 80 if args.stocks else 81
    if args.months is None:
        args.months = max_months
    if not 1 <= args.months <= max_months:
        parser.error(f"--months peab olema 1–{max_months}.")
    if args.model and not os.getenv("OPENAI_API_KEY"):
        parser.error("AI-režiim vajab keskkonnamuutujat OPENAI_API_KEY.")
    print("MAI v0.9 | ajalooline EUR NAV | näidisraha | "
          + (f"OpenAI: {args.model}" if args.model else "reeglipõhine"))
    if args.stocks:
        aktsiakatse(args.months, args.model)
    else:
        katse(list(andmed()), args.months, args.model)
