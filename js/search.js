(function(){
var data=null,busy=false;
function init(f){var q=f.querySelector("input"),box=f.querySelector(".sres"),x=f.querySelector(".sclear"),cur=-1;
if(!q||!box)return;
function norm(s){return s.toLowerCase().replace(/ä/g,"a").replace(/ö/g,"o").replace(/ü/g,"u").replace(/ß/g,"s")}
function esc(s){return s.replace(/[&<>"]/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]})}
var wait=[];function load(cb){if(data)return cb();wait.push(cb);if(busy)return;busy=true;(window.SEARCH_INDEX?Promise.resolve(window.SEARCH_INDEX):fetch("/search-index.json").then(function(r){return r.json()})).then(function(d){data=d.map(function(e){e.nt=norm(e.i?e.t.slice(e.t.indexOf(": ")+2):e.t);e.nx=norm(e.x);e.np=e.p.map(norm);e.na=e.nx+" "+e.np.join(" ");e.ns=e.s.map(norm);return e});var w=wait;wait=[];w.forEach(function(f){f()})}).catch(function(){busy=false;wait=[]})}
function hl(text,terms){var n=norm(text),m=[];terms.forEach(function(t){var i=-1;while((i=n.indexOf(t,i+1))>-1){m.push([i,i+t.length])}});m.sort(function(a,b){return a[0]-b[0]});var o="",p=0;m.forEach(function(r){if(r[0]<p)return;o+=esc(text.slice(p,r[0]))+"<mark>"+esc(text.slice(r[0],r[1]))+"</mark>";p=r[1]});return o+esc(text.slice(p))}
function pageOf(e,base,alt){if(base.every(function(b){return alt[b].some(function(t){return e.nt.indexOf(t)>-1})}))return -1;for(var i=0;i<e.np.length;i++){if(base.every(function(b){return alt[b].some(function(t){return e.np[i].indexOf(t)>-1})}))return i}return -1}
function snip(e,terms,base,alt,pg){if(pg>-1){var n=e.np[pg],pos=-1;terms.forEach(function(t){var j=n.indexOf(t);if(j>-1&&(pos<0||j<pos))pos=j});var a=Math.max(0,pos-45),b=Math.min(e.p[pg].length,pos+85);return "<em>Arbeitsblatt, Seite "+(pg+1)+":</em> "+(a>0?"… ":"")+hl(e.p[pg].slice(a,b),terms)+(b<e.p[pg].length?" …":"")}
for(var i=0;i<e.s.length;i++){if(base.every(function(b){return alt[b].some(function(t){return e.ns[i].indexOf(t)>-1})}))return hl(e.s[i],terms)}
var pos=-1;terms.forEach(function(t){var i=e.nx.indexOf(t);if(i>-1&&(pos<0||i<pos))pos=i});if(pos<0)return"";var a=Math.max(0,pos-45),b=Math.min(e.x.length,pos+85);var ex=e.x.slice(a,b);return(a>0?"… ":"")+hl(ex,terms)+(b<e.x.length?" …":"")}
function run(){var v=q.value.trim();x.style.display=v?"block":"none";cur=-1;if(v.length<2){box.innerHTML="";return}
load(function(){var base=norm(v).split(/\s+/).filter(Boolean),alt={},terms=[];base.forEach(function(t){var u=t.replace(/ae/g,"a").replace(/oe/g,"o").replace(/ue/g,"u");alt[t]=u!==t?[t,u]:[t];alt[t].forEach(function(z){if(terms.indexOf(z)<0)terms.push(z)})});var res=[];
data.forEach(function(e){var sc=0,ok=base.every(function(b){var best=0;alt[b].forEach(function(t){var s=0;if(e.nt.indexOf(t)>-1)s+=20;if(e.ns.some(function(z){return z.indexOf(t)>-1}))s+=10;var i=e.na.indexOf(t);if(i>-1){s+=2;var c=0;while(i>-1&&c<5){c++;i=e.na.indexOf(t,i+1)}s+=c}if(s>best)best=s});return best>0&&(sc+=best,true)});if(/^(Quiz|Game)/.test(e.t))sc*=0.6;if(ok)res.push([sc,e])});
res.sort(function(a,b){return b[0]-a[0]});var it={},cnt={};res.forEach(function(r){if(r[1].i)it[r[1].u.split("/")[2]]=1});res=res.filter(function(r){var e=r[1];if(!e.i)return true;var k=e.u.split("/")[2];cnt[k]=(cnt[k]||0)+1;return cnt[k]<=3});
if(!res.length){box.innerHTML='<li class="snone">Keine Treffer. Schau bei den <a href="/themenbereiche/" style="display:inline;border:0;padding:0;color:var(--red)">Themenbereichen</a> vorbei oder probiere einen anderen Begriff.</li>';return}
box.innerHTML=res.slice(0,8).map(function(r){var e=r[1],pg=(e.i||it[e.u.split("/")[2]])?-1:pageOf(e,base,alt),s=snip(e,terms,base,alt,pg),u=e.u+(pg>-1?"?s="+encodeURIComponent(base.join(" "))+"#seite-"+(pg+1):"");return '<li><a href="'+u+'"><b>'+hl(e.t,terms)+'</b>'+(s?'<small>'+s+'</small>':'')+'</a></li>'}).join("")})}
q.addEventListener("focus",function(){load(function(){})},{once:true});
q.addEventListener("input",run);
x.addEventListener("click",function(){q.value="";run();q.focus()});
q.addEventListener("keydown",function(ev){var as=box.querySelectorAll("a");if(ev.key==="Escape"){q.value="";run();return}
if(ev.key==="ArrowDown"||ev.key==="ArrowUp"){if(!as.length)return;ev.preventDefault();cur=ev.key==="ArrowDown"?Math.min(as.length-1,cur+1):Math.max(0,cur-1);as.forEach(function(a,i){a.classList.toggle("on",i===cur)});as[cur].scrollIntoView({block:"nearest"})}
if(ev.key==="Enter"){var t=as[cur>-1?cur:0];if(t)t.click()}});
}
var fs=document.querySelectorAll("form.sfield");for(var i=0;i<fs.length;i++)init(fs[i])})();