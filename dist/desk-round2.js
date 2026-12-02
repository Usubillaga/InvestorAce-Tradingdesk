/* Keep a reconciled snapshot while checking the live report. */
const DeskRoundTwo = (() => {
  const current='https://usubillaga.github.io/InvestorAce/paper-round2.json';
  let data, cached=true, pending, lastCheck=0;
  function language() {
    const lang=new URLSearchParams(location.search).get('lang') || navigator.language.slice(0,2);
    return Object.hasOwn(RoundTwo.words,lang)?lang:'de';
  }
  function show() {
    const panel=document.querySelector('[data-round2-desk]');
    if (!panel) return;
    const lang=language();
    const nav=document.createElement('nav');
    nav.className='ia-pp-lang';
    for (const [code,name] of Object.entries({de:'Deutsch',en:'English',es:'Español'})) {
      const a=document.createElement('a'), url=new URL(location.href);
      url.searchParams.set('lang',code);
      a.href=url.href;
      a.hreflang=code;
      a.textContent=name;
      if(lang===code) a.setAttribute('aria-current','true');
      nav.append(a,' ');
    }
    const opened=[...panel.querySelectorAll('details')].map(d=>d.open);
    panel.innerHTML=data?RoundTwo.draw(data,lang,cached):RoundTwo.words[lang].error;
    panel.prepend(nav);
    panel.querySelectorAll('details').forEach((el,i)=>{el.open=Boolean(opened[i]);});
  }
  const closeEnough=(a,b)=>Number.isFinite(a) && Number.isFinite(b) && Math.abs(a-b)<=0.02;
  const sessionDate=d=>typeof d==='string' && /^\d{4}-\d{2}-\d{2}$/.test(d) && Number.isFinite(Date.parse(d));
  function reconciles(report) {
    const {entry,end,mark,built,fx,accounts,benchmark}=report;
    if (![entry,end,mark].every(sessionDate) || mark<entry || mark>end ||
        !built || !Number.isFinite(Date.parse(built)) || !Number.isFinite(fx) || fx<=0 ||
        !benchmark || typeof benchmark!=='object' ||
        !closeEnough(accounts.rules.capital,accounts.score.capital)) return false;
    return [accounts.rules,accounts.score].every(book=>{
      if (book.capital<=0 || !Array.isArray(book.positions) || !Array.isArray(book.days) ||
          book.days.at(-1)?.day!==mark || !Array.isArray(book.pending_days??[]) ||
          ![...book.days,...(book.pending_days??[])].every(row=>row && sessionDate(row.day) && Array.isArray(row.missing))) return false;
      let opening=0, closing=0;
      for (const p of book.positions) {
        const rate=p?.currency==='EUR'?1:p?.currency==='USD'?fx:NaN;
        if (!p || typeof p.symbol!=='string' || !Number.isInteger(p.shares) || p.shares<=0 ||
            !Number.isFinite(p.entry) || p.entry<=0 || !Number.isFinite(p.close) || p.close<=0 ||
            !Number.isFinite(rate)) return false;
        opening+=p.shares*p.entry*rate;
        closing+=p.shares*p.close*rate;
      }
      return closeEnough(book.invested,opening) && closeEnough(book.cash,book.capital-opening) &&
             closeEnough(book.days.at(-1).nav,book.cash+closing);
    });
  }
  async function refresh() {
    if (!data) {
      try {
        const bundled=await RoundTwo.get('paper-round2.json');
        if (reconciles(bundled)) {data=bundled;show();}
      } catch {}
    }
    cached=true;
    try {
      const next=await RoundTwo.get(current);
      const comparable=!data || (next.entry===data.entry && next.end===data.end &&
        next.mark>=data.mark && Date.parse(next.built)>=Date.parse(data.built));
      if (comparable && reconciles(next)) {data=next;cached=false;}
    } catch {}
    show();
  }
  return {
    label:()=>RoundTwo.words[language()].title,
    mount(main) {
      if(!main.querySelector('[data-round2-desk]')) {
        main.replaceChildren(document.createElement('section'));
        main.firstElementChild.setAttribute('data-round2-desk','');
        if(data) show();
        else main.firstElementChild.setAttribute('aria-busy','true');
      }
      if(!pending && Date.now()-lastCheck>60000) {
        lastCheck=Date.now();
        pending=refresh().finally(()=>{pending=null; main.querySelector('[data-round2-desk]')?.removeAttribute('aria-busy');});
      }
    }
  };
})();
