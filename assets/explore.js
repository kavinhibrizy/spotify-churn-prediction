// Every view reads aggregate counts or stored notebook output. No model runs in the browser.
export default function({parentElement: root, data}) {
  const $ = q => root.querySelector(q);
  const all = q => Array.from(root.querySelectorAll(q));
  const write = (q,value) => { $(q).textContent=value; };
  const fmt = n => n.toLocaleString("en-US");
  const pct = n => n == null ? "—" : (100*n).toFixed(1)+"%";
  const element=(tag,cls,label)=>{
    const e=document.createElement(tag);
    if(cls)e.className=cls;
    if(label!==undefined)e.textContent=label;
    return e;
  };
  function options(id,items) {
    $(id).replaceChildren(...items.map(v=>new Option(v,v)));
  }
  function show(name){
    all(".page").forEach(p=>p.hidden=p.id!==name);
    all(".tabs button").forEach(b=>b.setAttribute("aria-pressed",b.dataset.page===name));
    if(name==="notebook")showFigure();
  }
  all(".tabs button").forEach(b=>b.onclick=()=>show(b.dataset.page));
  const {tp,fp}=data.sweep;
  const P=tp[0], N=fp[0], total=P+N;
  write("#population",fmt(total)+" listeners · "+fmt(P)+" churners");
  write("#auc","AUC "+data.auc.toFixed(4));
  write("#ap","AP "+data.ap.toFixed(4));
  const slider=$("#cutoff");
  const range=Array.from({length:1001},(_,i)=>i);
  const scores=range.map(i=>{
    const a=tp[i],b=fp[i],alerts=a+b;
    return {tp:a,fp:b,fn:P-a,tn:N-b,precision:alerts?a/alerts:null,
            recall:a/P,fpr:b/N,f1:2*a/(P+alerts),accuracy:(a+N-b)/total};
  });
  const ticks=(selector,labels)=>$(selector).replaceChildren(...labels.map(t=>element("span","",t)));
  function grid(area,topLabel){
    for(const v of [25,50,75,100]){
      const line=element("div","grid");
      line.style.bottom=v+"%";
      if(v===100)line.append(element("span","",topLabel));
      area.prepend(line);
    }
  }
  // The histogram is zoomed to the occupied range. The slider covers the full unit interval.
  const change=range.slice(0,-1).filter(i=>tp[i]+fp[i]>tp[i+1]+fp[i+1]);
  const lower=Math.max(0,Math.floor((change[0]-8)/20)*20);
  const upper=Math.min(1000,Math.ceil((change.at(-1)+8)/20)*20);
  const width=upper-lower, bin=width/40;
  const bars=Array.from({length:40},(_,j)=>{
    const i=Math.round(lower+j*bin),end=Math.round(lower+(j+1)*bin);
    return [fp[i]-fp[end],tp[i]-tp[end],i,end];
  });
  const peak=Math.max(...bars.map(([a,b])=>a+b));
  const stack=(type,h)=>{
    const item=element("span",type);item.style.height=(100*h)+"%";return item;
  };
  grid($("#hist"),peak+" rows");
  $("#hist .bars").replaceChildren(...bars.map(([a,b,i,end])=>{
    const item=element("div","stack");
    item.append(stack("retained",a/peak),stack("churned",b/peak));
    item.title=(i/1000).toFixed(3)+" – "+(end/1000).toFixed(3)+" · "+a+" retained · "+b+" churned";
    return item;
  }));
  ticks("#axis",Array.from({length:5},(_,j)=>((lower+j*width/4)/1000).toFixed(2)));
  function dragCut(e) {
    const rect=$("#hist").getBoundingClientRect();
    update(Math.round(lower+Math.max(0,Math.min(1,(e.clientX-rect.left)/rect.width))*width));
  }
  $("#hist").onpointerdown=e=>{$("#hist").setPointerCapture(e.pointerId);dragCut(e);};
  $("#hist").onpointermove=e=>{if($("#hist").hasPointerCapture(e.pointerId))dragCut(e);};
  function curve(id,x,y,baseline,vertical){
    const area=$(id),svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
    svg.setAttribute("viewBox","0 0 100 100");svg.setAttribute("preserveAspectRatio","none");
    function line(d,color,weight=1,dash=""){
      const path=document.createElementNS(svg.namespaceURI,"path");
      for(const [k,v] of Object.entries({d,stroke:color,fill:"none","stroke-width":weight,"stroke-dasharray":dash,"vector-effect":"non-scaling-stroke"}))path.setAttribute(k,v);
      svg.append(path);
    }
    for(const f of [0,.25,.5,.75,1]){
      line("M0 "+100*f+"H100 M"+100*f+" 0V100","#353535");
      const xx=element("i","xx",f),yy=element("i","yy",f);
      xx.style.left=100*f+"%";yy.style.bottom=100*f+"%";area.append(xx,yy);
    }
    line(baseline,"#aaa",1.5,"5 5");
    const points=range.filter(i=>scores[i][y]!==null);
    line(points.map((i,j)=>(j?"L":"M")+scores[i][x]*100+" "+(1-scores[i][y])*100).join(" "),"#1ed760",2.5);
    const mark=element("span","marker");
    area.append(svg,mark);
    area.before(element("div","byline",vertical+" ↑"));
    area.onclick=e=>{
      const r=area.getBoundingClientRect();
      const distance=i=>Math.hypot(e.clientX-r.left-scores[i][x]*r.width,e.clientY-r.bottom+scores[i][y]*r.height);
      update(points.reduce((best,i)=>distance(i)<distance(best)?i:best,points[0]));
    };
    return s=>{
      mark.hidden=s[y]===null;
      mark.style.left=100*s[x]+"%";mark.style.bottom=100*s[y]+"%";
      mark.title=x+" "+pct(s[x])+" · "+y+" "+pct(s[y]);
    };
  }
  const roc=curve("#roc","fpr","recall","M0 100L100 0","True positive rate");
  const pr=curve("#pr","recall","precision","M0 "+100*N/total+"H100","Precision");
  const description={
    tn:n=>fmt(n)+" retained listeners were correctly left unflagged.",
    fp:n=>fmt(n)+" retained listeners were incorrectly flagged for churn.",
    fn:n=>fmt(n)+" of "+fmt(P)+" actual churners fell below the cutoff.",
    tp:n=>fmt(n)+" of "+fmt(P)+" actual churners scored at or above the cutoff."
  };
  const stacks=all("#hist .stack");
  // The cutoff may split a bin. Use cumulative class counts for its exact share.
  function highlight(selected,i){
    const positive=selected==="tp"||selected==="fn";
    const above=selected==="tp"||selected==="fp";
    const counts=positive?tp:fp;
    stacks.forEach((stack,j)=>{
      const [a,b,start,end]=bars[j];
      const count=positive?b:a;
      const cutoff=Math.min(end,Math.max(start,i));
      const subset=above?counts[cutoff]-counts[end]:counts[start]-counts[cutoff];
      const share=count?100*subset/count+"%":"0%";
      for(const [idx,segment] of Array.from(stack.children).entries()){
        segment.style.setProperty("--highlight",!selected?"100%":idx===Number(positive)?share:"0%");
      }
    });
  }
  let selected=null;
  Object.keys(description).forEach(id=>$("#"+id).onclick=()=>{selected=selected===id?null:id;update(+slider.value);});
  function update(i){
    slider.value=i;
    const s=scores[i], threshold=(i/1000).toFixed(3), flagged=s.tp+s.fp;
    const position=Math.min(1,Math.max(0,(i-lower)/width));
    write("#threshold-text",threshold);
    slider.setAttribute("aria-valuetext",threshold);
    $("#hist .cursor").style.left=100*position+"%";
    $("#hist .shade").style.width=100*(1-position)+"%";
    $("#hist .cursor").className="cursor"+(position<.12?" edge start":position>.88?" edge":"")+(i<lower||i>upper?" outside":"");
    $("#hist .grid span").style.left=position<.3?"auto":"0";
    $("#hist .grid span").style.right=position<.3?"0":"auto";
    write("#hist .cursor span",i>upper?threshold+" →":i<lower?"← "+threshold:threshold);
    all("[data-t]").forEach(b=>b.setAttribute("aria-pressed",+b.dataset.t===i));
    for(const key of Object.keys(description)){
      const cell=$("#"+key), good=key==="tn"||key==="tp";
      cell.className=good?"good":"bad";
      const ratio=s[key]/(key==="tn"||key==="fp"?N:P);
      cell.style.backgroundColor=good?"rgba(30,215,96,"+(.06+.19*ratio)+")":"rgba(245,118,85,"+(.06+.20*ratio)+")";
      cell.setAttribute("aria-pressed",selected===key);
      cell.querySelector("b").textContent=fmt(s[key]);
    }
    highlight(selected,i);
    write(".explain",selected?description[selected](s[selected])+" Select again to clear.":"Select a cell to highlight those listeners in the histogram.");
    $(".metrics").replaceChildren(...[["Accuracy",pct(s.accuracy)],["Precision",pct(s.precision)],["Recall",pct(s.recall)],["F1 score",s.f1.toFixed(3)]].map(([name,num])=>{
      const group=element("div"); group.append(element("span","",name),element("b","",num));return group;
    }));
    write("#threshold .takeaway",!flagged?
      pct(s.accuracy)+" accuracy, but all "+fmt(P)+" churners are missed. Precision is undefined because nobody was flagged.":
      flagged===total?"Everyone is flagged. Recall reaches 100%, with "+fmt(N)+" false alarms.":
      "At "+threshold+", the model flags "+fmt(flagged)+" listeners. It catches "+fmt(s.tp)+" churners and raises "+fmt(s.fp)+" false alarms.");
    roc(s);pr(s);
  }
  slider.oninput=()=>update(+slider.value);
  all("[data-t]").forEach(b=>b.onclick=()=>update(+b.dataset.t));
  update(260);

  const features=data.features;
  options("#feature",Object.keys(features));options("#plan",Object.keys(Object.values(features)[0].counts));
  function distributions(){
    const feature=features[$("#feature").value],plan=$("#plan").value;
    const [a,b]=feature.counts[plan],sum=xs=>xs.reduce((x,y)=>x+y,0),an=sum(a),bn=sum(b);
    const rates=a.map((v,j)=>[v/(an||1),b[j]/(bn||1)]);
    const max=Math.max(...rates.flat());
    const bound=i=>String(+feature.bounds[i].toFixed(3));
    const area=$("#feature-chart");
    area.replaceChildren();
    grid(area,pct(max));
    write("#f-title",$("#feature").value+" · "+fmt(an+bn)+" listeners");
    ticks("#f-axis",[0,4,8,12,16].map(bound));
    write("#features-summary",fmt(an)+" retained · "+fmt(bn)+" churned · "+pct(bn/(an+bn))+" churn rate. The bars compare the distribution within each class. The selected bin below the chart uses listeners in that bin as the denominator.");
    const most=a.map((v,i)=>v+b[i]).reduce((k,v,i)=>v>a[k]+b[k]?i:k,0);
    rates.forEach(([stay,churn],i)=>{
      const button=element("button");
      const label=bound(i)+" to "+bound(i+1);
      button.setAttribute("aria-label",label);
      button.append(stack("retained",stay/max),stack("churned",churn/max));
      button.title=label+" · Retained "+pct(stay)+" · Churned "+pct(churn);
      button.onclick=()=>{
        all("#feature-chart button").forEach(el=>el.setAttribute("aria-pressed",el===button));
        const count=a[i]+b[i];
        write("#bin-facts",label+" · "+(count?fmt(b[i])+" of "+fmt(count)+" churned ("+pct(b[i]/count)+"). "+fmt(a[i])+" stayed."+(count<100||Math.min(a[i],b[i])<10?" Small sample.":""):"No listeners in this bin."));
      };
      area.append(button);if(i===most)button.click();
    });
  }
  $("#feature").onchange=$("#plan").onchange=distributions;distributions();

  const metrics={"Validation AUC":"roc_auc_mean","Training AUC":"train_roc_auc","Average precision":"pr_auc_mean","Recall":"recall_mean","Precision":"precision_mean","F1":"f1_mean"};
  options("#ranking",Object.keys(metrics));
  function compare(){
    const key=metrics[$("#ranking").value],area=$("#model-chart");
    area.replaceChildren();
    const paired=key==="roc_auc_mean"||key==="train_roc_auc";
    $("#pair-key").hidden=!paired;
    [...data.models].sort((a,b)=>b[key]-a[key]).forEach((row,i)=>{
      const button=element("button","model"+(paired?" paired":""));
      const rail=element("span","rail"),values=element("b");
      for(const metric of paired?["train_roc_auc","roc_auc_mean"]:[key]){
        const bar=element("span"),value=element("span","",row[metric].toFixed(3));
        const track=element("span","track");
        bar.style.width=100*row[metric]+"%";
        track.append(bar);rail.append(track);values.append(value);
      }
      if(paired){
        const ref=element("em");ref.style.left="50%";ref.title="Chance · 0.50";rail.append(ref);
        button.setAttribute("aria-label",row.model+" training AUC "+row.train_roc_auc.toFixed(3)+", validation AUC "+row.roc_auc_mean.toFixed(3));
      }
      button.append(element("span","",row.model),rail,values);
      button.onclick=()=>{
        all(".model").forEach(b=>b.setAttribute("aria-pressed",b===button));
        write("#model-facts",row.model+" · Training AUC "+row.train_roc_auc.toFixed(3)+" · Validation AUC "+row.roc_auc_mean.toFixed(3)+" · Fold SD "+row.roc_auc_std.toFixed(3)+". The training score exceeds validation by "+(row.train_roc_auc-row.roc_auc_mean).toFixed(3)+".");
      };
      area.append(button);if(i===0)button.click();
    });
  }
  $("#ranking").onchange=compare;compare();
  const figures=data.figures;
  options("#figure",figures.map((f,i)=>(i+1)+" / "+figures.length+" · "+f.title));
  function zoom(on){
    $(".figure").classList.toggle("zoomed",on);
    $(".zoom").setAttribute("aria-pressed",on);
    write(".zoom",on?"Fit chart":"Zoom chart");
    $(".figure").scrollTo(0,0);
  }
  $(".zoom").onclick=()=>zoom(!$(".figure").classList.contains("zoomed"));
  $("#notebook-image").onclick=$(".zoom").onclick;
  function showFigure(){
    zoom(false);
    const f=figures[$("#figure").selectedIndex];
    $("#notebook-image").src="data:image/png;base64,"+f.image;
    $("#notebook-image").alt=f.title;
    write("#figure-note",f.note);
    write("#notebook code",f.code);
  }
  $("#figure").onchange=showFigure;
  function move(step){const picker=$("#figure");picker.selectedIndex=(picker.selectedIndex+step+figures.length)%figures.length;showFigure();}
  $(".back").onclick=()=>move(-1);
  $(".forward").onclick=()=>move(1);
  $(".archive-link").onclick=()=>{$("#figure").selectedIndex=1;show("notebook");$(".tabs").scrollIntoView({block:"center"});};
}
