import argparse, json, re, time, math
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]
MODULES = ["finance", "inventory", "sales", "procurement", "hr_payroll"]
STOP = set("the and for with from this that then have when your into unable cannot does not are was were has how what why please".split())

def tokens(s):
    return [x for x in re.findall(r"[a-z0-9]+", (s or "").lower()) if x not in STOP and len(x)>1]

def load_kb(path):
    tickets=json.loads(Path(path).read_text())
    docs=[]
    for t in tickets:
        text=" ".join(str(t.get(k) or "") for k in ["subject","description","attachments_text","root_cause","solution","error_codes","config_keys","resolution_steps"])
        docs.append({"id":t["ticket_id"],"type":"ticket","module":t.get("module") or "other","text":text,"data":t})
    for m in MODULES:
        p=ROOT/f"data/modules/{m}.txt"
        if p.exists():
            docs.append({"id":"MOD-"+m.upper(),"type":"module_note","module":m,"text":p.read_text(),"data":None})
    return docs

def retrieve(ticket, docs, limit=5):
    q=tokens(" ".join(str(ticket.get(k) or "") for k in ["subject","description","attachments_text"]))
    qset=set(q)
    scored=[]
    for d in docs:
        dt=tokens(d["text"]); c=Counter(dt)
        overlap=sum(1 for x in qset if c[x])
        if not overlap: continue
        # smoothed TF-IDF-like score with length normalization
        score=sum((1+math.log(c[x]))*math.log(1+len(docs)/(1+sum(1 for z in docs if x in set(tokens(z["text"]))))) for x in qset if c[x])
        score=score/(1+0.12*math.sqrt(len(dt)))
        if d["module"] == ticket.get("module"): score*=1.08
        scored.append((score,d))
    scored.sort(key=lambda x:x[0], reverse=True)
    return scored[:limit]

def classify(ticket, retrieved):
    text=(" ".join(str(ticket.get(k) or "") for k in ["subject","description","attachments_text"])).lower()
    scores={}
    keywords={
      "finance":["invoice","bill","bank","payment","ledger","tax","vat","gst","journal","reconcile","account","period","ap","ar","fin-"],
      "inventory":["stock","warehouse","inventory","valuation","item","batch","serial","grn","bin","lot","inv-","shelf","count","store","goods","use-by","expiry"],
      "sales":["sales","order","customer","invoice","dispatch","shipment","quote","credit note","so-","discount","coupon","birthday","customer print","language"],
      "procurement":["purchase","vendor","supplier","po ","procurement","requisition","approval","receipt","buying","buyer","ordered","surplus"],
      "hr_payroll":["payroll","salary","employee","attendance","leave","payslip","tax deduction","hr-","time sheet","half day","bank day"]
    }
    for m,ks in keywords.items(): scores[m]=sum(2 if k.endswith("-") else 1 for k in ks if k in text)
    for _,d in retrieved:
        if d["type"]=="ticket": scores[d["module"]]=scores.get(d["module"],0)+0.35
    best=max(scores,key=scores.get)
    return best if scores[best]>0 else "other"

def analyse(ticket, docs):
    start=time.perf_counter()
    retrieved=retrieve(ticket,docs)
    module=classify(ticket,retrieved)
    text=(" ".join(str(ticket.get(k) or "") for k in ["subject","description","attachments_text"])).lower()
    out_scope=["training","train our","new report","build us","custom development","pricing","quotation for","hardware purchase","implementation project","workshop"]
    solvable=not any(x in text for x in out_scope)
    # Clarity is based on whether the ticket includes actionable detail.
    vague_phrases=["system not working","not working","issue","problem","help needed","urgent"]
    word_count=len(tokens(text))
    has_identifier=bool(re.search(r"\b[A-Z]{2,5}[-_][A-Z0-9-]{2,}\b", " ".join(str(ticket.get(k) or "") for k in ["subject","description","attachments_text"]), re.I))
    has_error=any(x in text for x in ["error","failed","failure","cannot","unable","not loading","doesn't","timeout","stuck"])
    unclear_markers=["no sample","no example","don't have","do not have","not sure","maybe","which customer","no context","not clear","workshop","still says","look twice","look doubled","days look","which screen"]
    clear=word_count>=9 and (has_identifier or has_error or len(retrieved)>0) and not any(p==text.strip() for p in vague_phrases) and not any(k in text for k in unclear_markers)
    missing=[]
    if not clear:
        missing=["ERP module or screen","exact error message or code","steps immediately before the issue","record/document number and approximate time"]
    suggested=None if clear else "Please specify the ERP module and screen, the exact error message/code, the steps taken before the issue, and the affected record/document number."
    top_score=retrieved[0][0] if retrieved else 0
    top=retrieved[0][1] if retrieved else None
    # Only a strong historical match can support a proposed fix.
    relevant=[(s,d) for s,d in retrieved if d["type"]=="ticket"][:3]
    evidence=bool(relevant and top_score>0.12)
    dev_terms=["database","sql","server","deadlock","patch","hotfix","bug","code defect","api failure","job crashed","developer"]
    dev=evidence and ((relevant[0][1]["data"].get("resolved_by_role")=="developer") or any(k in text for k in dev_terms))
    if not solvable:
        visibility="manual"; solution=None; tech=None
    elif not clear or not evidence:
        visibility="manual"; solution={"summary":"More information or human review is required before a reliable fix can be recommended.","steps":["Collect the missing details listed in the clarity section.","Route to the support team for review."],"audience":"support"}; tech=None
    elif dev:
        visibility="technical_restricted"
        solution={"summary":"This issue requires technical-team investigation. It has been escalated; technical repair details are restricted.","steps":["Avoid repeating the affected operation until the technical team confirms it is safe."],"audience":"client"}
        td=relevant[0][1]["data"]
        tech={"root_cause_hypothesis":td.get("root_cause","Review the matching historical technical issue."),"fix_steps":td.get("resolution_steps") or [td.get("solution","Investigate the matching issue.")],"affected_components":[module]}
    else:
        visibility="direct"; tech=None
        td=relevant[0][1]["data"]
        solution={"summary":td.get("solution","Review the matching support guidance."),"steps":td.get("resolution_steps") or ["Follow the documented support procedure."],"audience":"client"}
    citations=[]
    for score,d in retrieved:
        citations.append({"source_type":d["type"],"id":d["id"],"relevance":round(min(1,score/(top_score or 1)),4),"quote":None})
    confidence=round(min(.95,(.25 if clear else .1)+(.35 if evidence else 0)+(.2 if len(relevant)>1 else 0)+(.1 if module!="other" else 0)),3)
    elapsed=(time.perf_counter()-start)*1000
    return {"ticket_id":ticket.get("ticket_id","UNKNOWN"),
      "solvable_by_ai":{"value":solvable,"confidence":.9 if not solvable else .8,"reason":"Out-of-scope request routed to a person." if not solvable else "Standard support request; answerability depends on clarity and retrieved evidence."},
      "clarity":{"is_clear":clear,"missing_information":missing,"suggested_rewrite":suggested},
      "classification":{"module":module},"requires_technical_team":bool(dev),"visibility":visibility,
      "solution":solution,"technical_solution":tech,"citations":citations,
      "similar_ticket_ids":[d["id"] for _,d in relevant],"confidence":confidence,
      "telemetry":{"latency_ms":round(elapsed,3),"input_tokens":0,"output_tokens":0,"cost_usd":0.0,"model":"deterministic-tfidf-style-retrieval"}}

def f1(gold,pred):
    tp=sum(bool(g) and bool(p) for g,p in zip(gold,pred)); fp=sum((not bool(g)) and bool(p) for g,p in zip(gold,pred)); fn=sum(bool(g) and (not bool(p)) for g,p in zip(gold,pred))
    return round(2*tp/(2*tp+fp+fn),4) if (2*tp+fp+fn) else 1.0

def evaluate(gold_path,out_path,docs):
    rows=json.loads(Path(gold_path).read_text()); preds=[analyse(x["input"],docs) for x in rows]
    solv=sum(p["solvable_by_ai"]["value"]==x["gold"]["solvable_by_ai"] for p,x in zip(preds,rows))/len(rows)
    clarity=f1([not x["gold"]["is_clear"] for x in rows],[not p["clarity"]["is_clear"] for p in preds])
    tech=f1([x["gold"]["requires_technical_team"] for x in rows],[p["requires_technical_team"] for p in preds])
    eligible=[(p,x) for p,x in zip(preds,rows) if x["gold"]["relevant_source_ids"]]
    hit=sum(bool(set(c["id"] for c in p["citations"]) & set(x["gold"]["relevant_source_ids"])) for p,x in eligible)/len(eligible) if eligible else 0
    cost=sum(p["telemetry"]["cost_usd"] for p in preds)/len(preds)
    result={"schema_version":"1.0","candidate_name":"Tanish Magar","dataset":"practice_tickets.json","n_tickets":len(rows),"metrics":{"solvability_accuracy":round(solv,4),"clarity_f1":clarity,"technical_routing_f1":tech,"citation_hit_rate":round(hit,4),"avg_cost_usd_per_ticket":round(cost,4)}}
    Path(out_path).parent.mkdir(parents=True,exist_ok=True); Path(out_path).write_text(json.dumps(result,indent=2))
    return result

def view(pred,role,user=None,assigned=None):
    # Role and identity come exclusively from CLI flags, never ticket content.
    base={k:pred[k] for k in ["ticket_id","solvable_by_ai","clarity","classification","requires_technical_team","visibility","solution","citations","confidence","telemetry"]}
    if role=="developer" and user and assigned and user==assigned and pred.get("requires_technical_team"):
        base["technical_solution"]=pred.get("technical_solution")
    elif pred.get("requires_technical_team"):
        base["technical_notice"]="Escalated to technical team." if role=="client" else "Technical issue requiring developer investigation."
    return base

def main():
    ap=argparse.ArgumentParser(); sub=ap.add_subparsers(dest="cmd",required=True)
    a=sub.add_parser("index"); a.add_argument("--tickets",required=True)
    a=sub.add_parser("predict"); a.add_argument("--input",required=True); a.add_argument("--output",required=True)
    a=sub.add_parser("evaluate"); a.add_argument("--gold",required=True); a.add_argument("--out",required=True)
    a=sub.add_parser("view"); a.add_argument("--predictions",required=True); a.add_argument("--ticket-id",required=True); a.add_argument("--role",required=True,choices=["client","support","functional","developer"]); a.add_argument("--user"); a.add_argument("--assigned-to")
    args=ap.parse_args(); docs=load_kb(ROOT/"data/tickets/past_tickets.json")
    if args.cmd=="index":
        # Index is rebuilt deterministically from the source data; no mutable index required.
        print(f"Knowledge base ready: {len(docs)} sources")
    elif args.cmd=="predict":
        with open(args.input) as f, open(args.output,"w") as o:
            for line in f:
                try: p=analyse(json.loads(line),docs)
                except Exception as e:
                    p=analyse({"ticket_id":"UNKNOWN","subject":"","description":""},docs); p["visibility"]="manual"; p["solution"]=None
                o.write(json.dumps(p)+"\n")
        print(f"Wrote predictions to {args.output}")
    elif args.cmd=="evaluate":
        print(json.dumps(evaluate(args.gold,args.out,docs),indent=2))
    else:
        preds=[json.loads(x) for x in open(args.predictions) if x.strip()]
        p=next((x for x in preds if x["ticket_id"]==args.ticket_id),None)
        if p is None: raise SystemExit("ticket not found")
        print(json.dumps(view(p,args.role,args.user,args.assigned_to),indent=2))

if __name__=="__main__": main()
