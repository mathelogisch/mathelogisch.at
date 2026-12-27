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
