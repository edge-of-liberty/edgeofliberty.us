import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const source=readFileSync(new URL('../../booktest/validation.js',import.meta.url),'utf8');
const {validCardName,setupErrors,vendorLink,requiredProfileFields,validateProfile,validateEmail,validateCode,showErrors}=await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
const base={name:'Horse Dog Creations',contactName:'Example Vendor',phone:'(219) 555-0100',shortDescription:'Handmade textiles'};
test('new registrations require contact details and the short description',()=>{
 assert.deepEqual(requiredProfileFields(false),['name','contactName','phone','shortDescription']);
 assert.deepEqual(Object.keys(validateProfile({})).sort(),['contactName','name','phone','shortDescription']);
 assert.deepEqual(validateProfile(base),{});
 assert.deepEqual(validateProfile({...base,description:'',products:''}),{});
});
test('returning page edits retain saved details and do not require contact fields',()=>{
 assert.deepEqual(requiredProfileFields(true),['name','shortDescription']);
 assert.deepEqual(validateProfile({name:'Existing vendor',shortDescription:'Handmade textiles'},{returning:true}),{});
 assert.deepEqual(validateProfile({},{returning:true,editing:false}),{});
 assert.deepEqual(requiredProfileFields(true,false),[]);
});
test('existing server length, whitespace, email and control-character rules are enforced',()=>{
 for(const [field,value] of [['name','A'],['name','  '],['name','x'.repeat(161)],['contactName','\n'],['contactName','Two\nNames'],['phone',' '],['website','x'.repeat(2049)],['publicEmail','invalid'],['description','bad\u0000text']]){
  assert.ok(validateProfile({...base,[field]:value})[field],field);
 }
 assert.deepEqual(validateProfile({...base,website:'example.org',description:'First\n\nSecond',publicEmail:' person@example.com '}),{});
 assert.ok(validateEmail(''));assert.ok(validateEmail('local@host'));assert.equal(validateEmail(' person@example.com '),'');
 assert.ok(validateCode('123'));assert.ok(validateCode('abcdef'));assert.equal(validateCode('123456'),'');
});
test('inline errors mark and focus the relevant field without losing its value',()=>{
 const error={textContent:'',hidden:true};const attrs={};let focused=false;
 const field={name:'name',value:'Original text',setAttribute:(k,v)=>attrs[k]=v,removeAttribute:k=>delete attrs[k],focus:()=>focused=true};
 const form={id:'registration-form',querySelectorAll:()=>[field],elements:{name:field}};
 const original=globalThis.document;globalThis.document={getElementById:()=>error};
 try{
  assert.equal(showErrors(form,{name:'Enter your business name.'}),false);assert.equal(attrs['aria-invalid'],'true');assert.equal(error.hidden,false);assert.ok(focused);
  assert.equal(field.value,'Original text');assert.equal(showErrors(form,{}),true);assert.equal(error.hidden,true);assert.equal(attrs['aria-invalid'],undefined);
 }finally{globalThis.document=original;}
});
test('visible profile labels identify requirements and keep optional content together',()=>{
 const html=readFileSync(new URL('../../booktest/index.html',import.meta.url),'utf8');
 for(const text of ['Business name','Contact name','Contact phone','Short description'])assert.ok(html.includes(text+' <span class="field-requirement">Required</span>'));
 for(const text of ['About the vendor','Products and services','Website','Public Email Address'])assert.ok(html.includes(text+' <span class="field-requirement">Optional</span>'));
 assert.match(html,/Registration information/);assert.match(html,/Your vendor page/);assert.match(html,/id="saved-information"/);
});

const {shortDescriptionState}=await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
test('short description uses trimmed 10–70 character bounds and an accurate counter',()=>{
 for(const length of [0,9,10,40,69,70,71]){
  const text='x'.repeat(length),state=shortDescriptionState('  '+text+'  ');
  assert.equal(state.count,length);assert.equal(state.counter,`${length}/70`);assert.equal(state.text,text);assert.equal(!!state.error,length<10||length>70);
  assert.equal(!!validateProfile({...base,shortDescription:text}).shortDescription,length<10||length>70);
 }
 assert.ok(shortDescriptionState('Handmade\ntextiles').error);
 assert.equal(shortDescriptionState('😀'.repeat(10)).counter,'10/70');
});
test('public links accept handles, platform paths and existing URLs, rejecting ambiguous text',()=>{
 for(const [key,raw,expected] of [['instagram','mybusiness','https://www.instagram.com/mybusiness/'],['facebook','groups/mybusiness','https://www.facebook.com/groups/mybusiness'],['tiktok','/@shop','https://www.tiktok.com/@shop'],['youtube','@shop','https://www.youtube.com/@shop'],['youtube','channel/UCExample','https://www.youtube.com/channel/UCExample']])assert.equal(vendorLink(key,raw),expected);
 const channel='https://www.youtube.com/channel/UCExample?view=1';
 assert.equal(vendorLink('youtube',channel),channel);
 assert.match(validateProfile({...base,youtube:'PlainName'}).youtube,/@handle/);
 assert.equal(vendorLink('unsupported','@shop'),null);
 const url='https://www.instagram.com/Shop/?ref=site';assert.equal(vendorLink('instagram',url),url);
 for(const value of ['not a handle','//example.com','javascript:alert(1)','a/b','https://bad','@'])assert.ok(validateProfile({...base,instagram:value}).instagram);
});
test('leaving a social field expands handles, preserves invalid text and allows corrections without refocusing',()=>{
 const original=globalThis.document;
 globalThis.document={createElement:()=>({setAttribute(){}})};
 try{
  for(const [name,value,expected] of [
   ['facebook','shop','https://www.facebook.com/shop'],
   ['instagram','@shop','https://www.instagram.com/shop/'],
   ['youtube','@shop','https://www.youtube.com/@shop'],
   ['tiktok','shop','https://www.tiktok.com/@shop'],
   ['website','doghorse.com','https://doghorse.com'],['store','etsy.com/doghorse','https://etsy.com/doghorse']
  ]){
   const listeners={},attrs={};
   const field={name,value,closest:()=>null,after:e=>field.error=e,getAttribute:()=>null,
    setAttribute:(k,v)=>attrs[k]=v,removeAttribute:k=>delete attrs[k],addEventListener:(k,fn)=>listeners[k]=fn};
   setupErrors({id:'registration-form',querySelectorAll:()=>[field]});
   listeners.blur?.();assert.equal(field.value,expected);

   listeners.blur();assert.equal(field.value,expected);
   field.value='bad input';listeners.blur();
   assert.equal(field.value,'bad input');assert.equal(attrs['aria-invalid'],'true');
   assert.equal(field.error.hidden,false);assert.match(field.error.textContent,/@handle|web address/);
   field.value=value;listeners.input();listeners.blur();
   assert.equal(field.value,expected);assert.ok(field.error.hidden);assert.equal(attrs['aria-invalid'],undefined);
   field.value='';listeners.blur();assert.equal(field.value,'');assert.ok(field.error.hidden);
  }
 }finally{globalThis.document=original;}
});
test('Horse Dog Creations contact, URL and optional cardholder checks',()=>{
 for(const [key,value] of [['phone','219-555'],['contactName','Horse'],['contactName','H Dog'],['publicEmail','bad..address@example.org'],['publicPhone','123'],['store','javascript:bad'],['website','https:///host.com']])
  assert.ok(validateProfile({...base,[key]:value})[key]);
 for(const phone of ['2195550123','(219) 555-0123','219 555 0123'])
  assert.deepEqual(validateProfile({...base,phone,publicEmail:'',publicPhone:''}),{});
 for(const name of ['','José O’Neil','Jamie Lee'])assert.ok(validCardName(name));
 for(const name of ['1','1234','Jamie 123'])assert.ok(!validCardName(name));
});
