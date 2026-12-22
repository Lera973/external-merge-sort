export const $=id=>document.getElementById(id);
export const fmt=(n,d=3)=>Number(n).toLocaleString('ru-RU',{maximumFractionDigits:d,minimumFractionDigits:d});
export function download(name,text){const url=URL.createObjectURL(new Blob([text],{type:'text/csv;charset=utf-8'})),a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
export function table(id,rows){const body=$(id);body.replaceChildren();for(const row of rows){const tr=document.createElement('tr');for(const value of row){const td=document.createElement('td');td.textContent=String(value);tr.append(td);}body.append(tr);}}
export function message(id,text,bad=false){$(id).textContent=text;$(id).classList.toggle('error',bad);}
export async function readFile(file,max=4*1024*1024){if(!file)throw Error('Сначала выберите CSV-файл.');if(file.size>max)throw Error(`Файл превышает ${max/1024/1024} МБ.`);return new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer());}
