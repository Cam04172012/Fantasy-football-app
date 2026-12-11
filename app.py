#!/usr/bin/env python3
"""My Fantasy, web version. Settings come from your host's environment variables."""
import base64
import json
import os
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# ---- SETTINGS ------------------------------------------------------------
LEAGUE_ID = os.environ.get("LEAGUE_ID", "")
SEASON    = os.environ.get("SEASON", "2026")
ESPN_S2   = os.environ.get("ESPN_S2", "")
SWID      = os.environ.get("SWID", "")
TEAM_ID   = os.environ.get("TEAM_ID", "")
PASSWORD  = os.environ.get("APP_PASSWORD", "")
PORT      = int(os.environ.get("PORT", "8000"))
# --------------------------------------------------------------------------


def fetch_league():
    if not LEAGUE_ID:
        raise ValueError("Add a LEAGUE_ID environment variable on your host.")
    url = ("https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl/"
           f"seasons/{SEASON}/segments/0/leagues/{LEAGUE_ID}"
           "?view=mTeam&view=mRoster&view=mMatchup&view=mMatchupScore&view=mSettings")
    headers = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
    if ESPN_S2 and SWID:
        headers["Cookie"] = f"espn_s2={ESPN_S2}; SWID={SWID}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=20) as r:
        data = json.load(r)
    data["me"] = {"swid": SWID, "teamId": TEAM_ID}
    return data


PAGE = r"""<!doctype html>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>My Fantasy</title>
<style>
:root{color-scheme:light dark;--bg:#eef3ef;--card:#fff;--ink:#142019;--dim:#5d6b62;--turf:#17603a;--flag:#a96500;--line:#d5dfd8}
@media(prefers-color-scheme:dark){:root{--bg:#0f1913;--card:#18251d;--ink:#e8f0ea;--dim:#9aaca0;--turf:#237a4c;--flag:#f0b64a;--line:#2b3b30}}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.4 system-ui,sans-serif}
main{max-width:560px;margin:auto;padding:16px}
h2{font-size:1.1rem;margin:24px 0 8px}
#score{background:var(--turf);color:#fff;border-radius:14px;padding:18px}
.side{display:flex;justify-content:space-between;align-items:center;gap:12px}
.side b{font-size:2rem;font-variant-numeric:tabular-nums}
table{width:100%;border-collapse:collapse;background:var(--card);border-radius:10px;font-variant-numeric:tabular-nums}
td,th{padding:8px;border-bottom:1px solid var(--line);text-align:left}
td.n,th.n{text-align:right}
small{color:var(--dim)} .hurt{color:var(--flag);font-weight:600}
tr.me{font-weight:700}
button{font:inherit;padding:8px 16px;margin-top:16px}
</style>
<main>
<div id="score">Loading your league…</div>
<div id="rest"></div>
<button onclick="load()">Refresh scores</button>
</main>
<script>
const SLOT={0:"QB",2:"RB",4:"WR",6:"TE",7:"OP",16:"D/ST",17:"K",20:"Bench",21:"IR",23:"Flex"};
const ORDER=[0,2,4,6,23,7,16,17,20,21];
const esc=s=>String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const nameOf=t=>t?(t.name||`${t.location} ${t.nickname}`):"Bye";
const num=v=>v==null?"–":v.toFixed(1);

async function load(){
  const box=document.getElementById("score"), rest=document.getElementById("rest");
  try{
    const d=await (await fetch("/data")).json();
    if(d.error) throw new Error(d.error);
    const week=d.scoringPeriodId, period=d.status.currentMatchupPeriod;
    const me=d.teams.find(t=>String(t.id)===d.me.teamId)
          ||d.teams.find(t=>(t.owners||[]).includes(d.me.swid));
    const table=[...d.teams].sort((a,b)=>
      (b.record.overall.wins-a.record.overall.wins)||(b.record.overall.pointsFor-a.record.overall.pointsFor));

    if(me){
      const game=d.schedule.find(g=>g.matchupPeriodId===period&&[g.home?.teamId,g.away?.teamId].includes(me.id));
      const sides=game?[game.home,game.away].filter(Boolean):[];
      sides.sort((a,b)=>(b.teamId===me.id)-(a.teamId===me.id));
      box.innerHTML=`<div>Week ${week}</div>`+(sides.map(s=>
        `<div class="side"><span>${esc(nameOf(d.teams.find(t=>t.id===s.teamId)))}</span><b>${num(s.totalPointsLive??s.totalPoints)}</b></div>`
      ).join("")||"No matchup this week")+(sides.length===1?"<div>Bye week</div>":"");
    }else{
      box.textContent="Set a TEAM_ID environment variable to see your team. IDs are listed in the standings below.";
    }

    let html="";
    if(me){
      const rows=[...me.roster.entries].sort((a,b)=>ORDER.indexOf(a.lineupSlotId)-ORDER.indexOf(b.lineupSlotId)).map(e=>{
        const p=e.playerPoolEntry.player;
        const stat=src=>p.stats?.find(s=>s.scoringPeriodId===week&&s.statSourceId===src&&s.statSplitTypeId===1)?.appliedTotal;
        const hurt=p.injuryStatus&&p.injuryStatus!=="ACTIVE"?` <span class="hurt">${esc(p.injuryStatus.replace(/_/g," ").toLowerCase())}</span>`:"";
        return `<tr><td><small>${SLOT[e.lineupSlotId]||""}</small></td><td>${esc(p.fullName)}${hurt}</td><td class="n"><small>${num(stat(1))}</small></td><td class="n">${num(stat(0))}</td></tr>`;
      }).join("");
      html+=`<h2>My lineup</h2><table><tr><th></th><th>Player</th><th class="n">Proj</th><th class="n">Pts</th></tr>${rows}</table>`;
    }
    html+=`<h2>Standings</h2><table><tr><th>Team</th><th class="n">Record</th><th class="n">Points</th></tr>`+table.map(t=>{
      const r=t.record.overall;
      return `<tr class="${t===me?"me":""}"><td>${esc(nameOf(t))} <small>ID ${t.id}</small></td><td class="n">${r.wins}-${r.losses}${r.ties?"-"+r.ties:""}</td><td class="n">${num(r.pointsFor)}</td></tr>`;
    }).join("")+"</table>";
    rest.innerHTML=html;
  }catch(err){ box.textContent=err.message; rest.innerHTML=""; }
}
load();
</script>
"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        login = "Basic " + base64.b64encode(f"me:{PASSWORD}".encode()).decode()
        if not PASSWORD or self.headers.get("Authorization") != login:
            self.send_response(401)
            self.send_header("WWW-Authenticate", 'Basic realm="My Fantasy"')
            self.end_headers()
            return
        if self.path == "/data":
            try:
                body = fetch_league()
            except urllib.error.HTTPError as e:
                hint = " Check ESPN_S2 and SWID." if e.code in (401, 403) else " Check LEAGUE_ID and SEASON."
                body = {"error": f"ESPN returned error {e.code}.{hint}"}
            except Exception as e:
                body = {"error": str(e)}
            self.send(json.dumps(body), "application/json")
        else:
            self.send(PAGE, "text/html; charset=utf-8")

    def send(self, text, kind):
        raw = text.encode()
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
