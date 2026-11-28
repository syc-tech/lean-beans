"""Rehearse the guided demo through the web UI with Playwright and Chrome."""
from playwright.sync_api import expect, sync_playwright

from demo import BOUNTY, SPROUT, TERM, workshop


def click(page,label):
    page.get_by_role("button",name=label,exact=True).click()


def sync(page):
    click(page,"Sync group")
    expect(page.get_by_role("status")).to_have_text("Group synchronized")


def search(observer,visible):
    click(observer,"Search")
    result=observer.get_by_text(BOUNTY,exact=True)
    if visible:
        expect(result).to_be_visible()
    else:
        expect(observer.get_by_text("No matching open tasks or bounties.")).to_be_visible()
        expect(result).to_have_count(0)
    expect(observer.get_by_text("3 responding nodes",exact=False)).to_be_visible()


def test_demo():
    with workshop() as urls, sync_playwright() as pw:
        browser=pw.chromium.launch(channel="chrome")
        pages={}
        for name,url in urls.items():
            page=browser.new_page()
            page.goto(url)
            expect(page.locator("#identity")).to_have_text(name)
            pages[name]=page
        issuer,author,observer=(pages[k] for k in ("Bea","Ari","Sam"))
        click(observer,"Bounties & open tasks")
        observer.get_by_role("searchbox").fill(BOUNTY)
        search(observer,False)
        for page in (issuer,author):
            click(page,SPROUT)
            click(page,"Tasks & bounties")
        click(issuer,"Propose mesh publication")
        expect(issuer.get_by_text("Waiting for Ari",exact=False)).to_contain_text("approve publication")
        sync(author)
        author.get_by_role("button",name="Approvals (1)",exact=True).click()
        click(author,"Approve and sign")
        sync(author)
        search(observer,True)
        click(author,"Tasks & bounties")
        author.get_by_text("Submit a proof",exact=True).click()
        term=author.get_by_label("Lean term")
        term.fill("True.intro")
        click(author,"Check and sign submission")
        expect(author.get_by_role("status")).to_contain_text("Lean rejected")
        term.fill(TERM)
        click(author,"Check and sign submission")
        expect(author.get_by_text("Waiting for Bea",exact=False)).to_contain_text("sign the proof from Ari")
        sync(issuer)
        click(issuer,"Sign this proof")
        sync(issuer)
        click(issuer,"Points")
        row=issuer.get_by_role("row").filter(has_text="Ari")
        expect(row.get_by_role("cell",name="10",exact=True)).to_be_visible()
        expect(row.get_by_role("cell",name="100.00%",exact=True)).to_be_visible()
        search(observer,False)
        click(issuer,"Object tree")
        click(issuer,BOUNTY)
        expect(issuer.get_by_role("heading",name=BOUNTY)).to_be_visible()
        issuer.get_by_role("button",name=TERM+" · ",exact=False).click()
        expect(issuer.get_by_text(TERM,exact=True).last).to_be_visible()
        click(issuer,"Git")
        expect(issuer.get_by_text("bean://",exact=False).first).to_be_visible()
        click(issuer,"History")
        expect(issuer.get_by_text("Save a private copy")).to_be_visible()
        browser.close()


if __name__=="__main__":
    test_demo()
    print("Browser rehearsal passed: publication, rejected proof, approved proof and payout.")
