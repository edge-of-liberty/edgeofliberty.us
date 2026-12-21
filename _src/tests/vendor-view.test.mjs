import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const load=async file=>import('data:text/javascript;base64,'+Buffer.from(readFileSync(new URL('../../booktest/'+file,import.meta.url),'utf8')).toString('base64'));
const {vendorView,previewPath}=await load('vendor-view.js');
const {canReview}=await load('review-state.js');
test('full-season vendors see status and can update their page without a purchase',()=>{
 const profile={existing:{annual:true,dates:Array(13).fill('2027-05-16')}};
 assert.equal(vendorView(profile).canPurchase,false);assert.match(vendorView(profile).status,/full 2027 season/);
 assert.equal(canReview(profile,false,[],true),true);assert.equal(canReview(profile,false,['2027-05-16']),false);
});
test('partial bookings and pending approval remain distinct',()=>{
 const profile={existing:{annual:false,dates:['2027-05-16']}};
 assert.equal(vendorView(profile).status,'1 date booked for 2027');assert.equal(vendorView(profile).canPurchase,true);
 assert.match(vendorView({...profile,approvalPending:true}).status,/awaiting organizer/);
});
test('preview only embeds a same-site vendor path, never arbitrary URLs',()=>{
 assert.equal(previewPath('https://www.edgeofliberty.us/luciano-orion/'),'/luciano-orion/');
 for(const url of ['javascript:alert(1)','https://attacker.example/page/','https://edgeofliberty.us.evil.com/page/',null])assert.equal(previewPath(url),null);
});
test('shared customer page has accessible preview and no sandbox copy or edit radio controls',()=>{
 const html=readFileSync(new URL('../../booktest/index.html',import.meta.url),'utf8');
 assert.match(html,/iframe id="vendor-frame" title=/);assert.match(html,/id="full-page" target="_blank"/);
 assert.doesNotMatch(html,/type="radio"|PayPal Sandbox|SANDBOX TEST/);
 assert.match(html,/id="purchase-controls"/);assert.match(html,/id="confirmed-email"/);
});

const {confirmationView,registrationSession}=await load('vendor-view.js');
test('page-only confirmation has no payment controls and a friendly title',()=>{
 const view=confirmationView({state:'submitted',mode:'sandbox',quote:{amountMinor:0}});
 assert.equal(view.pageOnly,true);assert.equal(view.payment,false);assert.equal(view.checkPayment,false);assert.equal(view.manage,true);
 assert.equal(view.title,'Your page changes have been submitted for review.');
});
test('payment status appears for unresolved paid transactions only',()=>{
 const result={mode:'sandbox',quote:{amountMinor:2500}};
 assert.equal(confirmationView({...result,state:'awaiting_approval'}).checkPayment,true);
 assert.equal(confirmationView({...result,state:'paid'}).checkPayment,false);
 assert.equal(confirmationView({...result,state:'pending_capture',quote:{amountMinor:0}}).checkPayment,false);
 assert.equal(confirmationView({...result,state:'awaiting_approval'}).manage,false);
});
test('paid confirmations stay on the receipt while other registration actions remain available',()=>{
 const result={mode:'sandbox',state:'paid',quote:{amountMinor:2500}};
 const view=confirmationView(result);
 assert.equal(view.manage,false);
 assert.equal(view.checkPayment,false);
 assert.equal(view.title,'Thank you! Your payment was received.');
 for(const state of ['failed','expired','cancelled'])assert.equal(confirmationView({...result,state}).manage,true);
 assert.equal(confirmationView({...result,mode:'complimentary',quote:{amountMinor:0}}).manage,true);
});
test('manage registration retains verified session but clears completed checkout',()=>{
 const values=new Map([['registration',JSON.stringify({token:'old',registration:'paid-order'})]]);
 const storage={getItem:k=>values.get(k),setItem:(k,v)=>values.set(k,v),removeItem:k=>values.delete(k)};
 assert.equal(registrationSession(storage,'registration').token,'old');
 assert.deepEqual(registrationSession(storage,'registration',true),{token:'old'});
 assert.deepEqual(registrationSession(storage,'registration'),{token:'old'});
 const html=readFileSync(new URL('../../booktest/index.html',import.meta.url),'utf8');
 assert.doesNotMatch(html,/Start another registration|id="start-new"/);
 assert.match(html,/href="\/">Return to The Edge of Liberty/);
 assert.match(html,/href="\/booktest\/\?manage=1"/);
});

const {resetRegistrationSessions}=await load('vendor-view.js');
test('booktest reset clears both local sessions and removes only the reset flag',()=>{
 const values=new Map([['eol-registration-paypal','old checkout'],['eol-registration-internal','old internal'],['unrelated','keep']]);
 const storage={getItem:k=>values.get(k),removeItem:k=>values.delete(k)};
 const params=new URLSearchParams('reset=1&flow=internal');
 assert.equal(resetRegistrationSessions(storage,'/booktest/',params),true);
 assert.deepEqual([...values],[['unrelated','keep']]);assert.equal(params.toString(),'flow=internal');
 assert.deepEqual(registrationSession(storage,'eol-registration-paypal'),{});
 assert.deepEqual(registrationSession(storage,'eol-registration-internal'),{});
});
test('reset is inert on book and without the exact opt-in',()=>{
 const storage={removeItem:()=>assert.fail('must not clear state')};
 for(const [path,query] of [['/book/','reset=1'],['/booktest/','reset=0'],['/','reset=1']]){
  const params=new URLSearchParams(query);assert.equal(resetRegistrationSessions(storage,path,params),false);assert.equal(params.toString(),query);
 }
});

test('shared questionnaire includes accessible SEO guidance and optional text fields',()=>{
 const html=readFileSync(new URL('../../booktest/index.html',import.meta.url),'utf8');
 const js=readFileSync(new URL('../../booktest/booking.js',import.meta.url),'utf8');
 for(const [field,id] of [['description','description-help'],['products','products-help']]){
  const tag=html.match(new RegExp('<textarea[^>]*name="'+field+'"[^>]*>'))[0];
  assert.doesNotMatch(tag,/required/);assert.ok(tag.includes('aria-describedby="'+id+' seo-tip"'));
  assert.ok(html.indexOf('id="'+id+'"')<html.indexOf(tag));
 }
 assert.match(html,/Tell visitors who you are, where you're based, and what makes your business special\./);
 assert.match(html,/Mentioning your products, specialties, and services helps customers/);
 assert.match(html,/SEO tip: Write naturally, using words customers might search for\./);
 assert.doesNotMatch(js,/\['name','contactName','phone','description','products'\]/);
});

const {profileNotice,profileValues}=await load('vendor-view.js');
test('full-season summary keeps booked dates without a duplicate notice',()=>{
 const profile={existing:{annual:true,dates:Array(13).fill('2027-05-16')}};
 assert.match(vendorView(profile).status,/full 2027 season/);assert.equal(profileNotice(profile),'');assert.equal(profile.existing.dates.length,13);
 assert.match(profileNotice({...profile,approvalPending:true}),/awaiting organizer/);
});
test('prefilling retains saved descriptions and never copies private contacts to public fields',()=>{
 const profile={confirmedEmail:'private@example.com',vendor:{name:'Saved business',profile:{shortDescription:'Saved handmade textiles',contactName:'Private Name',phone:'555-private',description:'Saved\n\nparagraph'}}};
 const values=profileValues(profile);assert.equal(values.shortDescription,'Saved handmade textiles');assert.equal(values.description,'Saved\n\nparagraph');assert.equal(values.publicEmail,'');assert.equal(values.publicPhone,'');
 profile.vendor.profile.publicEmail='public@example.com';profile.vendor.profile.publicPhone='555-public';
 assert.equal(profileValues(profile).publicEmail,'public@example.com');assert.equal(profileValues(profile).publicPhone,'555-public');
 profile.vendor.profile.shortDescription='x'.repeat(71);assert.equal(profileValues(profile).shortDescription.length,71);
});
test('payment failures and uncertainty have plain-language titles without claiming success',()=>{
 for(const state of ['failed','capturing','awaiting_approval','review','expired']){
  const view=confirmationView({state,mode:'sandbox',quote:{amountMinor:2500}});
  assert.doesNotMatch(view.title,/Registration:|payment was received/i);
 }
 assert.deepEqual(registrationSession({getItem:()=>null,setItem:()=>{}},'missing',true),{});
});

test('verified profile focuses the welcome before showing booked dates without scrolling to the bottom',async()=>{
 const {focusWelcome}=await load('vendor-view.js');
 const calls=[];
 focusWelcome({focus:options=>calls.push(options),scrollIntoView:options=>calls.push(options)});
 assert.deepEqual(calls,[{preventScroll:true},{block:'start',behavior:'instant'}]);
});

const {reviewRegistration,recoveryLink}=await load('vendor-view.js');
test('plain booking visits retain identity without restoring an old transaction',()=>{
 const id='a'.repeat(48),saved={token:'private',registration:id,option:'season'};
 for(const query of ['', 'cancel=1','manage=1','registration=wrong','registration='+'b'.repeat(48),'registration='+id+'&registration='+id]){
  assert.equal(reviewRegistration(saved,new URLSearchParams(query)),'');
 }
 assert.equal(saved.token,'private');
 assert.equal(recoveryLink(saved,false),'');
 const params=new URLSearchParams({registration:id});
 assert.equal(reviewRegistration(saved,params),id);
 assert.equal(reviewRegistration({...saved,token:''},params),'');
});
test('unfinished checkout has an explicit recovery path scoped to the original session',()=>{
 const saved={token:'private',registration:'b'.repeat(48),pending:true};
 for(const internal of [true,false]){
  const link=recoveryLink(saved,internal);
  assert.ok(!link.includes(saved.token));
  const params=new URL(link,'https://www.edgeofliberty.us').searchParams;
  assert.equal(params.get('flow')==='internal',internal);
  assert.equal(reviewRegistration(saved,params),saved.registration);
  assert.equal(reviewRegistration({},params),'');
 }
 assert.equal(recoveryLink({...saved,pending:false},false),'');
});
test('booking confirmation copy is independent of internal mail delivery state',()=>{
 for(const notifications of [undefined,{}, {vendor:'sending'}, {vendor:'accepted',administrator:'accepted'}]){
  const view=confirmationView({state:'paid',mode:'sandbox',quote:{amountMinor:2500},notifications});
  assert.equal(view.confirmation,'Check your email for your booking confirmation.');
 }
 for(const state of ['submitted','capturing','failed','review','cancelled']){
  assert.equal(confirmationView({state,quote:{amountMinor:0}}).confirmation,'');
 }
 const source=readFileSync(new URL('../../booktest/booking.js',import.meta.url),'utf8');
 assert.doesNotMatch(source,/result\.notifications|accepted for delivery|delivery is not yet confirmed/);
});

test('unbooked registration heading invites the vendor to register',()=>{
 assert.equal(vendorView({existing:{annual:false,dates:[]}}).status,'Register for the 2027 Craft Fair Season');
});
