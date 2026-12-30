(function(){
  var d=document.documentElement;
  function cur(){var t=d.getAttribute("data-theme");if(t)return t;return matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light"}
  function push(t){[].forEach.call(document.querySelectorAll("iframe"),function(f){try{f.contentDocument.documentElement.setAttribute("data-theme",t)}catch(e){}})}
  function apply(t){d.setAttribute("data-theme",t);push(t);var m=document.querySelector('meta[name=theme-color]');if(m)m.setAttribute("content",t==="dark"?"#121316":"#ffffff")}
  document.addEventListener("click",function(e){var b=e.target.closest&&e.target.closest("#themebtn");if(!b)return;var t=cur()==="dark"?"light":"dark";apply(t);try{localStorage.setItem("theme",t)}catch(x){}});
  matchMedia("(prefers-color-scheme: dark)").addEventListener&&matchMedia("(prefers-color-scheme: dark)").addEventListener("change",function(e){var s=null;try{s=localStorage.getItem("theme")}catch(x){}if(!s)apply(e.matches?"dark":"light")});
  function init(){push(cur());[].forEach.call(document.querySelectorAll("iframe"),function(f){f.addEventListener("load",function(){try{f.contentDocument.documentElement.setAttribute("data-theme",cur())}catch(e){}})})}
  if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init);else init();
})();

/* Wischgesten auf den Schritt-für-Schritt-Seiten: nach links = nächstes, nach rechts = vorheriges Element */
(function(){
  var NAV="nav.aufg-nav.top,nav.navrow[aria-label=Themen]";if(!document.querySelector(NAV))return;
  var x0=0,y0=0,t0=0,on=false,reduce=matchMedia("(prefers-reduced-motion: reduce)").matches;
  function vis(el){return !!(el.offsetWidth||el.offsetHeight||el.getClientRects().length)}
  function cur(){var n=[].filter.call(document.querySelectorAll(NAV),vis)[0];if(!n)return null;
    var m=n.closest("main")||document.querySelector("main");
    return {prev:n.querySelector('a.arr[aria-label^="Vorheriges"]'),next:n.querySelector('a.arr[aria-label^="Nächstes"]'),main:m}}
  function hscroll(el){for(;el&&el!==document.body;el=el.parentElement){var o=getComputedStyle(el).overflowX;if((o==="auto"||o==="scroll")&&el.scrollWidth>el.clientWidth+2)return true}return false}
  function blocked(el){return !el||!el.closest||el.closest("iframe,select,input,textarea,button,.zoomov,.pdf-pages,.pdfview")||hscroll(el)}
  try{var sd=sessionStorage.getItem("swipedir");sessionStorage.removeItem("swipedir");var c0=cur();
    if(sd&&!reduce&&c0&&c0.main){var m0=c0.main;m0.style.transform="translateX("+(-sd*36)+"px)";m0.style.opacity="0";
      requestAnimationFrame(function(){requestAnimationFrame(function(){m0.style.transition="transform .2s ease-out,opacity .2s ease-out";m0.style.transform="";m0.style.opacity=""})})}}catch(e){}
  document.addEventListener("touchstart",function(e){
    if(e.touches.length!==1||blocked(e.target)||document.querySelector(".zoomov")){on=false;return}
    var t=e.touches[0];x0=t.clientX;y0=t.clientY;t0=Date.now();on=true},{passive:true});
  document.addEventListener("touchend",function(e){
    if(!on)return;on=false;var t=e.changedTouches[0],dx=t.clientX-x0,dy=t.clientY-y0;
    if(Math.abs(dx)<70||Math.abs(dx)<Math.abs(dy)*1.6||Date.now()-t0>800)return;
    try{if(String(getSelection()))return}catch(x){}
    var c=cur();if(!c)return;var a=dx<0?c.next:c.prev;if(!a)return;var dir=dx<0?-1:1;
    try{sessionStorage.setItem("swipedir",String(dir))}catch(x){}
    function go(){if(c.main){c.main.style.transition="";c.main.style.transform="";c.main.style.opacity=""}a.click()}
    if(!reduce&&c.main){c.main.style.transition="transform .14s ease-in,opacity .14s ease-in";c.main.style.transform="translateX("+(dir*36)+"px)";c.main.style.opacity="0";setTimeout(go,120)}
    else go()},{passive:true});
  window.addEventListener("pageshow",function(e){if(e.persisted){var c=cur();if(c&&c.main){c.main.style.transition="";c.main.style.transform="";c.main.style.opacity=""}}});
})();
