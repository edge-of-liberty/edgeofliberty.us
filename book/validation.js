// Mirror the existing API questionnaire rules; availability stays server-authoritative.
export const emailPattern=/^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?\.[A-Za-z]{2,}$/;
export const profileLimits={contactName:100,phone:100,shortDescription:null,description:null,products:null,website:2048,store:2048,facebook:2048,instagram:2048,youtube:2048,tiktok:2048,publicEmail:254,publicPhone:100};
export function requiredProfileFields(returning,editing=true){return editing?(returning?['name','shortDescription']:['name','contactName','phone','shortDescription']):[];}
export function webAddress(raw){
 const text=raw.trim();
 if(!text)return '';
 if(/[\s\\<>"\x00-\x1f]/.test(text)||text.startsWith('/')||/^[a-z]+:/i.test(text)&&!/^https?:\/\/[^/]/i.test(text))return null;
 const link=/^https?:/i.test(text)?text:'https://'+text;
 try{
  const u=new URL(link);
  if(link.length>2048||u.username||u.password||!/^([a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}$/i.test(u.hostname))return null;
  return link;
 }catch{return null;}
}
const contactFields=['contactName','phone','publicPhone','publicEmail','website','store'];
function contactError(key,raw){
 const value=raw.trim();
 if(!value)return '';
 if(key==='contactName'){
  const parts=value.split(/\s+/);
  if(parts.length<2||parts.some(word=>(word.match(/\p{L}/gu)||[]).length<2))
   return 'Enter your first and last name with at least two letters in each word.';
 }
 if(['phone','publicPhone'].includes(key)&&!/^(?:\([2-9]\d{2}\)|[2-9]\d{2})[ .-]*[2-9]\d{2}[ .-]*\d{4}$/.test(value))
  return 'Enter a 10-digit US phone number, such as (219) 555-0123.';
 if(key==='publicEmail'&&(!emailPattern.test(value)||value.includes('..')||/^\.|\.@|@-|\.-|-\./.test(value)))
  return 'Enter a valid public email address or leave it blank.';
 if(['website','store'].includes(key)&&webAddress(value)===null)return 'Enter a web address such as example.com or etsy.com/shop/example.';
 return '';
}
export function validCardName(raw){
 const name=raw.trim();
 return !name||name.length<=100&&/^[\p{L}\p{M} .'’‐-]+$/u.test(name)&&(name.match(/\p{L}/gu)||[]).length>=2;
}
export function validateProfile(values,{returning=false,editing=true}={}){
 if(!editing)return {};
 const errors={};
 for(const key of requiredProfileFields(returning,editing))if(!String(values[key]??'').trim())errors[key]=({name:'Enter your business name.',contactName:'Enter a contact name.',phone:'Enter a contact phone number.',shortDescription:'Enter a short description of 10–70 characters.'})[key];
 const name=values.name??'';
 if(!errors.name&&(typeof name!=='string'||name.trim().length<2||name.length>160||/[\x00-\x1f\x7f]/.test(name)))errors.name='Use a business name of 2–160 characters, without line breaks.';
 for(const [key,max] of Object.entries(profileLimits)){
  const value=values[key]??'';
  if(typeof value!=='string'||/[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]/.test(value))errors[key]='Remove unsupported control characters.';
  else if(Object.hasOwn(linkPlatforms,key)&&vendorLink(key,value)===null)errors[key]=linkHint(key);
  else if(max!==null&&value.length>max)errors[key]=`Use no more than ${max} characters.`;
  else if(contactFields.includes(key)){
   const error=contactError(key,value);
   if(error)errors[key]=error;
  }
 }
 if(/[\r\n]/.test(String(values.contactName??'').trim()))errors.contactName='Enter the contact name on one line.';
 const short=shortDescriptionState(values.shortDescription??'');if(short.error)errors.shortDescription=short.error;
 if(values.publicEmail?.trim()&&!emailPattern.test(values.publicEmail.trim()))errors.publicEmail='Enter a valid public email address, or leave this optional field blank.';
 return errors;
}
export function validateEmail(value){return typeof value==='string'&&value.length<=254&&emailPattern.test(value.trim())?'':'Enter a valid email address, such as name@example.com.';}
export function validateCode(value){return /^\d{6}$/.test(value||'')?'':'Enter the six-digit code from your email.';}
function linkHint(key){
 return key==='youtube'?'Enter your YouTube @handle or full channel URL.':'Enter a username, @handle or complete profile URL.';
}
export function setupErrors(form){
 form.noValidate=true;
 for(const field of form.querySelectorAll('input:not([type=hidden]):not([type=checkbox]):not([type=radio]),textarea')){
  if(field.closest('.honeypot'))continue;
  const id=form.id+'-'+field.name+'-error';
  const error=document.createElement('p');error.id=id;error.className='field-error';error.hidden=true;error.setAttribute('aria-live','polite');
  (field.closest('label')||field).after(error);
  field.setAttribute('aria-describedby',[field.getAttribute('aria-describedby'),id].filter(Boolean).join(' '));
  const clear=()=>{error.hidden=true;error.textContent='';field.removeAttribute('aria-invalid');};
  field.addEventListener('input',clear);
  if(contactFields.includes(field.name))field.addEventListener('blur',()=>{
   const message=field.required&&!field.value.trim()?'Please complete this field.':contactError(field.name,field.value);
   if(message){
    error.textContent=message;error.hidden=false;field.setAttribute('aria-invalid','true');return;
   }
   clear();
   if(['website','store'].includes(field.name))field.value=webAddress(field.value);
  });
  if(Object.hasOwn(linkPlatforms,field.name))field.addEventListener('blur',()=>{
   const url=vendorLink(field.name,field.value);
   if(url===null){
    error.textContent=linkHint(field.name);
    error.hidden=false;
    field.setAttribute('aria-invalid','true');
    return;
   }
   clear();
   if(url!==field.value)field.value=url;
  });
 }
}
export function showErrors(form,errors){
 for(const field of form.querySelectorAll('input,textarea')){
  const error=document.getElementById(form.id+'-'+field.name+'-error');if(!error)continue;
  error.textContent=errors[field.name]||'';error.hidden=!error.textContent;
  if(error.textContent)field.setAttribute('aria-invalid','true');else field.removeAttribute('aria-invalid');
 }
 const first=Object.keys(errors)[0];if(first)form.elements[first]?.focus();
 return !first;
}

export function shortDescriptionState(value){
 const text=String(value).trim(),count=Array.from(text).length;
 const error=!count?'Enter a short description of 10–70 characters.':/[\r\n]/.test(text)?'Keep your short description on one line.':count<10?'Use at least 10 characters for your short description.':count>70?'Use no more than 70 characters. Your text has not been shortened.':'';
 return {text,count,counter:`${count}/70`,error};
}
// Same rules in the booking API and browser. Never turn arbitrary paths into links.
const linkPlatforms={facebook:'facebook.com',instagram:'instagram.com',tiktok:'tiktok.com',youtube:'youtube.com'};
export function vendorLink(field,value){
 const raw=value.trim(),domain=linkPlatforms[field];
 if(!Object.hasOwn(linkPlatforms,field))return null;
 if(!raw)return '';
 if(raw.length>2048||/[\s\\<>"\x00-\x1f]/.test(raw))return null;
 if(/^https?:\/\//i.test(raw)||/^(?:[a-z0-9-]+\.)+[a-z]{2,}(?:[/?#]|$)/i.test(raw)&&(raw.includes('/')||raw.endsWith(domain))){
  const link=/^https?:/i.test(raw)?raw:'https://'+raw;
  try{
   const u=new URL(link);
   if(!/^https?:\/\/[^/]/i.test(link)||u.username||u.password||!/^([a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}$/i.test(u.hostname))return null;
   return link.length<=2048?link:null;
  }catch{return null;}
 }
 if(raw.startsWith('//'))return null;
 const id=raw.replace(/^\//,'').replace(/\/$/,'').replace(/^@/,'');
 const prefix='https://www.'+domain+'/';
 if(field==='facebook'&&/^(groups\/[\w.-]+|profile\.php\?id=\d+)$/.test(id)||
    field==='youtube'&&/^(channel|c|user)\/[\w.-]+$/.test(id))return prefix+id;
 if(field==='youtube'&&!/^\/?@/.test(raw))return null;
 const pattern={facebook:/^[a-z0-9.]+$/i,instagram:/^[\w.]{1,30}$/,tiktok:/^[\w.]{1,24}$/,youtube:/^[\w.-]+$/};
 if(!pattern[field].test(id)||id.includes('..')||id.startsWith('.')||id.endsWith('.')||id.length>100)return null;
 return prefix+(['youtube','tiktok'].includes(field)?'@':'')+id+(field==='instagram'?'/':'');
}
