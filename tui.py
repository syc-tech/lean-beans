"""Keyboard-driven terminal workspace using the same node API as the web client."""
try:
    import curses
except ImportError:
    curses = None
import json
import textwrap


class Back(Exception):
    pass


def run(call):
    def workspace(screen):
        ui = Terminal(screen, call) if screen is not None else Console(call)
        while True:
            try:
                ws = call("workspace")
                title = "Beans   /   " + (ws["profile"] or ws["identity"])["name"]
                option = ui.menu(title, ["Sprouts", "Bounties & open tasks", "Note library", "Profiles", "Quit"])
                if option in (None, 4):
                    return
                if option == 0:
                    ui.capabilities(ws)
                elif option == 1:
                    ui.bounties(call("search", text=ui.input("Search by description, goal or sprout"))["items"])
                elif option == 2:
                    ui.library()
                else:
                    ui.profiles(ws)
            except Back:
                continue
            except (ValueError, OSError) as error:
                ui.view("Request failed", str(error))

    if curses is None:
        workspace(None)
    else:
        try:
            curses.setupterm()
        except curses.error:
            workspace(None)
            return
        curses.wrapper(workspace)


class Terminal:
    def __init__(self, screen, call):
        self.screen = screen
        self.call = call
        screen.keypad(True)
        try:
            curses.curs_set(0)
        except curses.error:
            pass

    def line(self, row, text, attr=0):
        height, width = self.screen.getmaxyx()
        if 0 <= row < height:
            try:
                self.screen.addnstr(row, 0, text, max(0, width - 1), attr)
            except curses.error:
                pass

    def frame(self, title, hint):
        self.screen.erase()
        self.line(0, title, curses.A_BOLD)
        self.line(self.screen.getmaxyx()[0]-1, hint, curses.A_DIM)

    def menu(self, title, labels):
        pos = 0
        while True:
            self.frame(title, "↑ ↓  Select     Enter  Open     q / Esc  Back")
            height = max(1, self.screen.getmaxyx()[0] - 4)
            start = max(0, pos-height+1)
            if not labels:
                self.line(2, "No entries")
            for row, label in enumerate(labels[start:start+height], 2):
                select = start + row - 2 == pos
                self.line(row, (" › " if select else "   ") + str(label).replace("\n", " "), curses.A_REVERSE if select else 0)
            key = self.screen.getch()
            if key in (ord("q"), 27):
                return None
            if key in (curses.KEY_UP, ord("k")):
                pos = max(0,pos-1)
            if key in (curses.KEY_DOWN, ord("j")):
                pos = min(max(0,len(labels)-1),pos+1)
            if labels and key in (10,13,curses.KEY_ENTER):
                return pos

    def choose(self, title, labels):
        idx = self.menu(title, labels)
        if idx is None:
            raise Back()
        return idx

    def input(self, label):
        self.frame(label, "Enter  Submit     Empty input  Cancel")
        self.screen.move(2,0)
        curses.echo()
        try:
            data = self.screen.getstr(1023).decode()
        finally:
            curses.noecho()
        if not data:
            raise Back()
        return data

    def view(self, title, text):
        offset = 0
        while True:
            height, width = self.screen.getmaxyx()
            lines = [line for p in text.splitlines() for line in (textwrap.wrap(p,max(1,width-2)) or [""])]
            size = max(1,height-4)
            self.frame(title,"↑ ↓ / Page  Scroll     Enter / q  Back")
            for i,line in enumerate(lines[offset:offset+size],2):
                self.line(i,line)
            key=self.screen.getch()
            if key in (10,13,27,ord("q")):
                return
            if key in (curses.KEY_DOWN, ord("j"), curses.KEY_NPAGE):
                offset=min(max(0,len(lines)-size),offset+(size if key==curses.KEY_NPAGE else 1))
            if key in (curses.KEY_UP, ord("k"), curses.KEY_PPAGE):
                offset=max(0,offset-(size if key==curses.KEY_PPAGE else 1))

    def bounties(self, items):
        idx=self.choose("Bounties", [str(b["reward"])+" credits   "+b.get("description",b["goal"]) for b in items])
        self.view("Bounty", json.dumps(items[idx],indent=2,ensure_ascii=False))

    def library(self):
        catalog=self.call("notes")
        local=catalog["project"]
        published=catalog["published"]
        idx=self.choose("Notes",local+[n["name"]+" / "+n.get("title",n["path"]) for n in published])
        if idx<len(local):
            self.view(local[idx],self.call("project-note",path=local[idx]))
        else:
            note=published[idx-len(local)]
            self.view(note.get("title",note["path"]),self.call("published-note",**note))

    def capabilities(self, ws):
        groups=sorted(ws["groups"],key=lambda g:g["name"])
        idx=self.choose("Sprouts",["Create sprout","Join sprout"]+[g["name"] for g in groups])
        if idx==0:
            name=self.input("Sprout name")
            ids=self.input("Member fingerprints separated by spaces, or - for just you")
            gid=self.call("create",name=name,members=[] if ids=="-" else ids.split())
        elif idx==1:
            gid=self.call("join",invite=self.input("Invitation"))
        else:
            gid=groups[idx-2]["id"]
        profiles=self.call("profiles")["items"]
        self.names={p["id"]:p["name"] for p in profiles}
        while True:
            ws=self.call("workspace")
            g=next(g for g in ws["groups"] if g["id"]==gid)
            choice=self.menu(g["name"],["Notes and modules","Approvals","Seeding","Members and invitation","Sync","Tasks & bounties","Points","History","Object tree","Git repository"])
            if choice is None:
                return
            try:
                if choice==0:
                    self.modules(g)
                elif choice==1:
                    items=[e for e in g["events"] if not e["committed"] and e["kind"]!="chat" and ws["identity"]["id"] not in e["signers"]]
                    e=items[self.choose("Pending approvals",[e.get("title",e["kind"])+" · "+e["id"][:12] for e in items])]
                    others=", ".join(self.person(k) for k in g["members"] if k not in e["signers"])
                    self.view("Review proposal","From "+self.person(e["author"])+"\nAwaiting signatures from "+others+"\n\n"+json.dumps(e,indent=2,ensure_ascii=False))
                    if self.choose("Inspect Git diff?",["Continue","Show diff"])==1:
                        patch=self.call("git-diff",gid=gid,event=e["id"])
                        self.view(patch["commit"],patch["diff"])
                    if self.choose("Sign this exact proposal?",["Leave pending","Approve and sign"])==1:
                        self.call("approve",gid=gid,event=e["id"])
                elif choice==2:
                    self.seeds(g,ws)
                elif choice==3:
                    self.view("Members and invitation",g["invite"]+"\n\n"+"\n".join(g["members"]))
                elif choice==8:
                    self.object_tree(g,ws)
                elif choice==9:
                    self.repository(g)
                elif choice==7:
                    self.history(g)
                elif choice==6:
                    self.points(g)
                elif choice==5:
                    self.tasks(g,ws)
                else:
                    self.view("Sync complete","Unreachable members: "+str(self.call("refresh",gid=gid)))
            except Back:
                continue

    def repository(self,g):
        changes=[e for e in g["events"] if e["kind"]=="git-change"]
        self.view("Git remote","bean://"+g["id"]+"\nPush to refs/heads/proposals/<name> for review.")
        if changes:
            e=changes[self.choose("Commits",[e["ref"]+" · "+e["commit"][:12] for e in changes])]
            self.view(e["commit"],self.call("git-diff",gid=g["id"],event=e["id"])["diff"])
            if e["committed"] and self.choose("Publish this commit and its full Git ancestry?",
                                               ["Back","Propose public access"])==1:
                self.call("append",gid=g["id"],event=dict(kind="git-public",parents=[e["id"]],commit=e["commit"]))

    def object_tree(self,g,ws):
        events={e["id"]:e for e in g["events"] if e["committed"]}
        path=[(g["id"],g["name"])]
        while path:
            here=path[-1][0]
            entries=[]
            for i,e in events.items():
                if e["kind"]=="reference" and e["parents"][0]==here:
                    entries.append((e["parents"][1],e["title"]+" → "+e["parents"][1][:12]))
                elif e["kind"]!="reference" and (here in e["parents"] or here==e.get("module")):
                    entries.append((i,e.get("title") or e.get("description") or e["kind"]+" · "+i[:12]))
            actions=["View object","Add named reference","Add typed object"]
            if here==g["id"] or events[here]["kind"]=="task":actions.append("Create subtask")
            idx=self.menu(" / ".join(label for _,label in path),actions+[label for _,label in entries])
            if idx is None:
                path.pop()
            elif idx>=len(actions):
                path.append(entries[idx-len(actions)])
            elif idx==0:
                self.view("Object",json.dumps(events.get(here,{"id":here}),indent=2,ensure_ascii=False))
            else:
                if idx==1:
                    choices=[e for e in events.values() if e["kind"]!="reference" and e["id"]!=here]
                    e=choices[self.choose("Reference target",[e.get("title") or e.get("description") or e["id"][:12] for e in choices])]
                    change=dict(kind="reference",parents=[here,e["id"]],title=self.input("Variable name"))
                elif idx==2:
                    change=dict(kind="binding",parents=[here],title=self.input("Name"),goal=self.input("Lean type"))
                    if self.choose("Value",["Type only","Provide term"]):change["term"]=self.input("Lean term")
                else:
                    change=dict(kind="task",parents=[here],description=self.input("Description"),
                                goal=self.input("Lean goal"),reward=int(self.input("Reward (0 for a task)")),
                                required=[ws["identity"]["id"]])
                self.call("append",gid=g["id"],event=change)
                return

    def history(self,g):
        r=g["retention"]
        self.view("Retained history",f"{r['active']} active, {r['discharged']} discharged.\nCheckpoint {r['generation']}: {r['checkpoint']}")
        options=["Stop private cache" if g["cache_enabled"] else "Keep private cache"]
        if r["pending"]:
            options.append("Approve checkpoint")
        elif g["invite"].startswith(self.call("workspace")["identity"]["id"]+"/"):
            options.append("Discharge eligible history now")
        if self.choose("Retention",options)==0:
            self.call("history-settings",gid=g["id"],enabled=not g["cache_enabled"])
        elif r["pending"]:
            self.call("approve",gid=g["id"],event=r["pending"]["id"])
        else:
            self.call("compact",gid=g["id"])

    def person(self,key):
        name=self.names.get(key)
        return f"{name} · {key[:12]}" if name else key[:12]

    def points(self,g):
        ledger=g["points"]
        lines=[f"{self.person(member)}   {b['points']} points   {b['percent']:.2f}%"
               for member,b in ledger["members"].items()]
        self.view("Sprout points · "+ledger["total"]+" total","\n".join(lines))
        options=["Award history"]+(["Propose allocation"] if g["committed"] else [])
        if self.choose("Points",options)==0:
            self.view("Awards",json.dumps(ledger["entries"],indent=2,ensure_ascii=False))
            return
        reason=self.input("Reason for the award")
        amounts={}
        for member in g["members"]:
            n=int(self.input("New points for "+self.person(member)+" (0 to skip)"))
            if n:
                amounts[member]=n
        self.view("Review allocation",reason+"\n"+json.dumps(amounts,indent=2))
        if self.choose("Sign this allocation?",["Cancel","Propose and sign"])==1:
            self.call("append",gid=g["id"],event=dict(kind="allocation",parents=[g["id"]],
                      amounts=amounts,description=reason))

    def profiles(self,ws):
        result=self.call("profiles")
        profiles=result["items"]
        title="Profiles (partial mesh results)" if result["partial"] else "Profiles"
        choice=self.choose(title,["Edit your public profile"]+
                           [p["name"]+" · "+p["id"][:12] for p in profiles])
        if choice:
            p=profiles[choice-1]
            self.view(p["name"],p["id"]+"\n\n"+p["description"])
            return
        old=ws["profile"]
        name=self.input("Public display name").strip()
        description=self.input("Public description (- for empty)")
        description="" if description=="-" else description
        self.view("Review public profile",name+"\n\n"+description)
        if self.choose("Publish signed profile?",["Cancel","Publish"])==1:
            self.call("publish-profile",name=name,description=description,revision=old["revision"] if old else 0)

    def tasks(self,g,ws):
        tasks=g["tasks"]
        requests=[b for b in ws["requests"] if b.get("sprout")==g["id"] or
                  ("sprout" not in b and g["service"]=="proof-requests")]
        options=["Create task or bounty"]+[("Completed · " if t["closed"] else "")+t["description"] for t in tasks]
        choice=self.choose("Tasks & bounties",options+[b["goal"] for b in requests])
        if choice >= len(options):
            self.view("Request",json.dumps(requests[choice-len(options)],indent=2))
            return
        if choice==0:
            description=self.input("Description")
            goal=self.input("Lean goal (Unit for a signature-only task)")
            reward=int(self.input("Reward in credits (0 for a task)"))
            roster=g["members"]
            indices=self.input("Required signers by number: "+"  ".join(f"{i+1} {self.person(k)}" for i,k in enumerate(roster)))
            selected=[int(i) for i in indices.split()]
            if not all(1<=i<=len(roster) for i in selected):
                raise ValueError("Choose members from the roster")
            event=dict(kind="task",parents=[g["id"]],description=description,goal=goal,
                       required=[roster[i-1] for i in selected],reward=reward)
        else:
            task=tasks[choice-1]
            self.view(task["description"],json.dumps(task,indent=2))
            if not task["committed"] or task["closed"]:
                return
            options=["Submit proof"]
            if not task["publishing"]:
                options.append("Propose mesh publication")
            action=options[self.choose(task["description"],options)]
            event=dict(parents=[task["id"]],kind="publish-task")
            if action=="Submit proof":
                refs=[e for e in g["events"] if e["kind"]=="reference" and e["committed"] and e["parents"][0]==task["id"]]
                uses=[e["id"] for e in refs if self.choose("Bind "+e["title"]+"?",["Skip","Use"])]
                event.update(kind="proof",term=self.input("Lean term"),uses=uses)
        self.call("append",gid=g["id"],event=event)

    def seeds(self,g,ws):
        items=[e for e in g["events"] if e["id"] in g["seeding"]]
        idx=self.choose("Seeding",["Propose object"]+[e.get("title","Markdown revision")+" · "+e["id"][:12] for e in items])
        if idx==0:
            paths=list(ws["objects"])
            path=paths[self.choose("Select published object",paths)]
            event=dict(kind="seed",parents=[g["id"]],source=ws["identity"]["id"],object=ws["objects"][path],title=path)
        else:
            e=items[idx-1]
            self.view("Seed authorization",json.dumps(e,indent=2,ensure_ascii=False))
            if self.choose("Withdraw this seed?",["Keep seeding","Propose withdrawal"])==0:
                return
            event=dict(kind="unseed",parents=[e["id"]])
        self.call("append",gid=g["id"],event=event)

    def modules(self,g):
        mods=[e for e in g["events"] if e["kind"]=="module" and e["committed"]]
        idx=self.choose("Notes and modules",["Propose module"]+[m["title"] for m in mods])
        if idx==0:
            fmt=["markdown","chat","package"][self.choose("Module type",["Markdown","Chat","Package"])]
            event=dict(kind="module",format=fmt,title=self.input("Module name"),parents=[g["id"]])
            if fmt=="package":
                event["reference"]=self.input("Package URL")
        else:
            m=mods[idx-1]
            if m["format"]=="package":
                self.view(m["title"],m["reference"])
                return
            items=[e for e in g["events"] if e.get("module")==m["id"] and e["kind"]==m["format"] and e["committed"]]
            choice=self.choose(m["title"],["Write "+("message" if m["format"]=="chat" else "revision")]+[e["text"][:80] for e in items])
            if choice:
                self.view(m["title"],items[choice-1]["text"])
                return
            parents={p for e in items for p in e["parents"]}
            event=dict(kind=m["format"],module=m["id"],text=self.input("Content"),
                       parents=[e["id"] for e in items if e["id"] not in parents] or [m["id"]])
            if m["format"]=="markdown" and self.choose("Publication",["Group members only","Publish and seed after approval"])==1:
                event["publish"]=True
        self.call("append",gid=g["id"],event=event)


class Console(Terminal):
    """Numbered terminal UI for platforms without curses."""
    def __init__(self, call):
        self.call = call

    def menu(self, title, labels):
        print("\n" + title)
        for n, label in enumerate(labels, 1):
            print(f"{n}. {label}")
        while True:
            choice = input("Selection (q to go back): ").strip()
            if choice in ("", "q"):
                return None
            if choice.isdigit() and 1 <= int(choice) <= len(labels):
                return int(choice)-1

    def input(self, label):
        text = input(label + ": ")
        if not text:
            raise Back()
        return text

    def view(self, title, text):
        print("\n" + title + "\n" + text)
        input("Press Enter to return.")
