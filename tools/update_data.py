#!/usr/bin/env python3
"""Refresh data/data.js from the public FPL API. Optional: the site works without running this."""
import json, urllib.request, urllib.error, os, datetime
import os
API=os.environ.get("AQ_API","https://fantasy.premierleague.com/api/")
import time
def get(p,tries=3):
    time.sleep(0.4)
    r=urllib.request.Request(API+p,headers={"User-Agent":"aquila-static-site"})
    for i in range(tries):
        try: return json.load(urllib.request.urlopen(r,timeout=60))
        except urllib.error.HTTPError as e:
            if e.code not in (429,502,503) or i==tries-1: raise
            time.sleep(1*(i+1))
b=get("bootstrap-static/"); fx=get("fixtures/")
cur=[e for e in b["events"] if e["finished"]]
last=cur[-1]["id"] if cur else 0
starts={}
for ev in range(max(1,last-3),last+1):
    for el in get(f"event/{ev}/live/")["elements"]:
        m=el["stats"]["minutes"]
        d=starts.setdefault(el["id"],{"min":0,"st":0,"pts":0})
        d["min"]+=m; d["st"]+= 1 if m>=45 else 0
        if ev==last: d["pts"]=el["stats"]["total_points"]
teams=[{"id":t["id"],"n":t["name"],"s":t["short_name"],"code":t["code"]} for t in b["teams"]]
pos={1:"GKP",2:"DEF",3:"MID",4:"FWD"}
pl=[]
for e in b["elements"]:
    s=starts.get(e["id"],{"min":0,"st":0,"pts":0})
    pl.append({"id":e["id"],"n":e["web_name"],"fn":e["first_name"]+" "+e["second_name"],"t":e["team"],"p":pos[e["element_type"]],
      "c":e["now_cost"],"tp":e["total_points"],"f":float(e["form"] or 0),"m":e["minutes"],"g":e["goals_scored"],"a":e["assists"],
      "cs":e["clean_sheets"],"yc":e["yellow_cards"],"rc":e["red_cards"],"st":e["status"],"news":e["news"],"cp":e["chance_of_playing_next_round"],
      "sel":e["selected_by_percent"],"photo":e["code"],"rs":s["st"],"rm":s["min"],"gwp":s["pts"],"bps":e["bps"],"ict":e["ict_index"],"own":e["own_goals"],"sn":e["squad_number"],"bd":e["birth_date"],"reg":e["region"],"xg":float(e["expected_goals"] or 0),"xa":float(e["expected_assists"] or 0),"sv":e["saves"],"starts":e["starts"]})
want=["goals_scored","assists","own_goals","yellow_cards","red_cards","saves","bonus","penalties_missed","penalties_saved"]
fxs=[]; fxst={}
for f in fx:
    st={}
    for s in f["stats"]:
        if s["identifier"] in want:
            st[s["identifier"]]={"h":[[x["element"],x["value"]] for x in s["h"]],"a":[[x["element"],x["value"]] for x in s["a"]]}
    fxs.append({"id":f["id"],"gw":f["event"],"ko":f["kickoff_time"],"h":f["team_h"],"a":f["team_a"],"hs":f["team_h_score"],"as":f["team_a_score"],
                "fin":bool(f["finished"] or f["finished_provisional"]),"started":f["started"],"min":f.get("minutes") or 0,"hd":f["team_h_difficulty"],"ad":f["team_a_difficulty"]})
    fxst[f["id"]]=st
# Per-gameweek lazy files: goal/card events per fixture plus each player's stats in that fixture.
F=["minutes","starts","total_points","bps","expected_goals","expected_assists","tackles","recoveries","clearances_blocks_interceptions","saves","bonus","goals_scored","assists","yellow_cards","red_cards","own_goals","goals_conceded","influence","creativity","threat"]
gwdir=os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","data","gw"); os.makedirs(gwdir,exist_ok=True)
fxgw={x["id"]:x["gw"] for x in fxs}
for ev in b["events"]:
    if not (ev["finished"] or ev["is_current"]): continue
    try: live=get(f"event/{ev['id']}/live/")["elements"]; miss=False
    except urllib.error.HTTPError as e:
        print("WARN gameweek",ev["id"],"live data unavailable from the API:",e.code); live=[]; miss=True
    per={}; multi=0
    for el in live:
        stt=el["stats"]
        if not stt["minutes"]: continue
        fids=[x["fixture"] for x in el["explain"]]
        if len(set(fids))!=1: multi+=1; continue
        row=[float(stt[k]) if k in("expected_goals","expected_assists","influence","creativity","threat") else stt[k] for k in F]
        per.setdefault(fids[0],{})[el["id"]]=row
    out={"gw":ev["id"],"fields":F,"multi":multi,"missing":miss,"fx":{}}
    for x in fxs:
        if x["gw"]==ev["id"]: out["fx"][x["id"]]={"st":fxst[x["id"]],"p":per.get(x["id"],{})}
    open(os.path.join(gwdir,f"{ev['id']}.js"),"w").write("window.AQ_GW=window.AQ_GW||{};AQ_GW["+str(ev["id"])+"]="+json.dumps(out,separators=(",",":"),ensure_ascii=False)+";\n")
data={"updated":datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"),"gw":last,
 "events":[{"id":e["id"],"name":e["name"],"dl":e["deadline_time"],"fin":e["finished"],"cur":e["is_current"],"next":e["is_next"]} for e in b["events"]],
 "teams":teams,"players":pl,"fixtures":fxs}
out=os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","data","data.js")
open(out,"w").write("window.AQ_DATA="+json.dumps(data,separators=(",",":"),ensure_ascii=False)+";\n")
print("wrote",out,len(pl),"players",len(fxs),"fixtures")
