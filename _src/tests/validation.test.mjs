import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const source=readFileSync(new URL('../../booktest/validation.js',import.meta.url),'utf8');
const {requiredProfileFields,validateProfile,validateEmail,validateCode,showErrors}=await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
const base={name:'Fixture Crafts',contactName:'Contact',phone:'555-0100'};
test('new registrations require only the established three profile fields',()=>{
 assert.deepEqual(requiredProfileFields(false),['name','contactName','phone']);
 assert.deepEqual(Object.keys(validateProfile({})).sort(),['contactName','name','phone']);
 assert.deepEqual(validateProfile(base),{});
 assert.deepEqual(validateProfile({...base,description:'',products:'',shortDescription:''}),{});
});
test('returning page edits retain saved details and do not require contact fields',()=>{
 assert.deepEqual(requiredProfileFields(true),['name']);
 assert.deepEqual(validateProfile({name:'Existing vendor'},{returning:true}),{});
 assert.deepEqual(validateProfile({},{returning:true,editing:false}),{});
 assert.deepEqual(requiredProfileFields(true,false),[]);
});
test('existing server length, whitespace, email and control-character rules are enforced',()=>{
 for(const [field,value] of [['name','A'],['name','  '],['name','x'.repeat(161)],['contactName','\n'],['contactName','Two\nNames'],['phone',' '],['website','x'.repeat(2049)],['publicEmail','invalid'],['description','bad\u0000text']]){
  assert.ok(validateProfile({...base,[field]:value})[field],field);
 }
 assert.deepEqual(validateProfile({...base,website:'social handle',description:'First\n\nSecond',publicEmail:' person@example.com '}),{});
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
 for(const text of ['Business name','Contact name','Contact phone'])assert.ok(html.includes(text+' <span class="field-requirement">Required</span>'));
 for(const text of ['About the vendor','Products and services','Short description','Website','Public contact email'])assert.ok(html.includes(text+' <span class="field-requirement">Optional</span>'));
 assert.match(html,/Registration information/);assert.match(html,/Optional vendor-page content/);assert.match(html,/id="saved-information"/);
});
