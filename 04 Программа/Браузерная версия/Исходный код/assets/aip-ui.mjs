import {sortingRows,sortRows,mergeFiles,csvText} from './core.mjs';
import {$,table,message,download,readFile} from './shared.mjs';
const sample=csvText([['ключ','значение'],...[7,2,7,-1,5,2,0,7,-1,4,2,9].map((k,i)=>[k,`Запись ${String(i).padStart(2,'0')}`])]);
const parts=[[[1,'А0'],[2,'А1'],[2,'А2'],[9,'А3']],[[0,'Б0'],[2,'Б1'],[7,'Б2']]].map(r=>csvText([['ключ','значение'],...r]));
let result;
function show(r,source){result=r;$('sort-result').hidden=false;$('source-info').textContent=source;$('rows-count').textContent=r.rows.length;$('runs-count').textContent=r.initial;$('passes-count').textContent=r.passes;table('sorted-rows',r.rows.slice(0,25).map(r=>[r.key,r.value]));$('trace').replaceChildren();r.stages.forEach(s=>{const li=document.createElement('li');li.className=s.kind==='pass'?'pass':'';li.textContent=s.kind==='run'?`${s.name} · ${s.rows} записей · ${s.keys.join(', ')}`:`${s.name}: входов ${s.inputs}, выходов ${s.outputs}`;$('trace').append(li);});message('sort-status','Готово. Порядок записей проверяется по числовому ключу; результат можно скачать.');}
async function action(fn){result=null;$('sort-result').hidden=true;try{await fn();}catch(e){message('sort-status',e.message,true);}}
function run(text,source){show(sortRows(sortingRows(text),Number($('chunk').value),Number($('fan').value)),source);}
$('sort-demo').onclick=()=>action(()=>run(sample,'Учебный пример: 12 записей'));
$('sort-own').onclick=()=>action(async()=>{const f=$('sort-file').files[0];run(await readFile(f),f.name);});
$('sort-example').onclick=()=>download('Пример 12 записей.csv',sample);
$('merge-demo').onclick=()=>action(()=>show(mergeFiles(parts),'Порядок входов: файл А; файл Б'));
$('merge-own').onclick=()=>action(async()=>{const files=[...$('merge-files').files];if(files.reduce((s,f)=>s+f.size,0)>4*1024*1024)throw Error('Общий размер файлов превышает 4 МБ.');const texts=[];for(const f of files)texts.push(await readFile(f));show(mergeFiles(texts),'Порядок входов: '+files.map(f=>f.name).join('; '));});
$('download-sort').onclick=()=>{if(result)download('Результат сортировки.csv',csvText([['ключ','значение'],...result.rows.map(r=>[r.key,r.value])]));};
