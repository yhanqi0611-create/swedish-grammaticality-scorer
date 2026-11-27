# DaLAJ paste-back review: 40 pairs, 10 per category, seed 0

Pairs available in `dalaj_pairs.jsonl`: 13048 total. Pure single-label: M (morphology) 4405, S (word order) 2358, O (orthography) 2728, L (lexical) 2557.
Multi-label or other pairs (not sampled): 1000.

Question for each pair: would a reader take the corrected sentence as fluent Swedish?
Write ok / not ok (and a short reason) after 'ok?'.

## 1. [M] row 25462  error_label='M'
- span [15, 21): 'senare' -> 'sent'
- original : En dag kom jag senare till en lektion.
- corrected: En dag kom jag sent till en lektion.
- ok?      : okish, feels a little weird because normally you would have the lesson in definitive form and the subject included i.e. “mattelektionen”, “svenska lektionen”

## 2. [M] row 27794  error_label='M'
- span [63, 65): 'ta' -> 'tar'
- original : Det är viktigt när du går på intervjun att du kommer i tid och ta på dig fina kläder.
- corrected: Det är viktigt när du går på intervjun att du kommer i tid och tar på dig fina kläder.
- ok?      : ok, could also use “klär dig fint” instead of “tar på dig fina kläder”

## 3. [M] row 2966  error_label='M'
- span [85, 96): 'jätteviktig' -> 'jätteviktigt'
- original : Till sist hoppas jag att rektorn kollar på vad jag har skrivit och tycker att det är jätteviktig att det finns ett riktigt café i skolan där man kan handla vad man vill, dricka eller mat.
- corrected: Till sist hoppas jag att rektorn kollar på vad jag har skrivit och tycker att det är jätteviktigt att det finns ett riktigt café i skolan där man kan handla vad man vill, dricka eller mat.
- ok?      : not ok, dryck or drycker (noun) instead of dricka (verb). In this context “där man kan handla något att dricka eller äta” would also work better because it’s a cafe and you wont just be able to buy “what you want”.

## 4. [M] row 16809  error_label='M'
- span [29, 38): 'bibliotek' -> 'biblioteket'
- original : Jag hörde att ni ska ta bort bibliotek.
- corrected: Jag hörde att ni ska ta bort biblioteket.
- ok?      : ok

## 5. [M] row 33098  error_label='M'
- span [50, 56): 'sätter' -> 'sätt'
- original : C-institution är en organisation som stöder olika sätter att komma tillsammans, och vi kan hitta idéer på deras hemsida eller på Facebook.
- corrected: C-institution är en organisation som stöder olika sätt att komma tillsammans, och vi kan hitta idéer på deras hemsida eller på Facebook.
- ok?      : not ok, komma tillsammans is very much a literal translation from english, so unless you mean “cum together” it is wrong. I would probably put “enas” or “olika saker att göra tillsammans” depending on what you want to say.

## 6. [M] row 31498  error_label='M'
- span [20, 24): 'fint' -> 'fin'
- original : Den stan har mycket fint natur och en sjö, du kan gå på promenad med vänner i skogen, och cykla.
- corrected: Den stan har mycket fin natur och en sjö, du kan gå på promenad med vänner i skogen, och cykla.
- ok?      : not ok, should not have “och” between fin natur and en sjö, unless you mean it’s by the lake you can take walks. Also we don’t use the oxford comma in swedish so remove the last comma.

## 7. [M] row 26747  error_label='M'
- span [4, 13): 'intervjua' -> 'intervjuar'
- original : Där intervjua Catharina Söderbergh tre personer med olika tankar om den obligatoriska svenskan i skolan i Finland.
- corrected: Där intervjuar Catharina Söderbergh tre personer med olika tankar om den obligatoriska svenskan i skolan i Finland.
- ok?      : ok

## 8. [M] row 19524  error_label='M'
- span [2, 5): 'ett' -> 'en'
- original : I ett moské, till exempel, måste män och kvinnor följa olika regler.
- corrected: I en moské, till exempel, måste män och kvinnor följa olika regler.
- ok?      : ok

## 9. [M] row 31016  error_label='M'
- span [50, 54): 'visa' -> 'visar'
- original : Dessutom är girighet en viktig orsak när man inte visa lojalitet mot sitt land och tjänar mer pengar på oetiska sätt.
- corrected: Dessutom är girighet en viktig orsak när man inte visar lojalitet mot sitt land och tjänar mer pengar på oetiska sätt.
- ok?      : not ok, weird to say “viktig orsak”. Use “viktig faktor” or ”stor orsak” instead. Also should be “en viktig faktor/stor orsak till att man inte visar”.  Should also say either “vill tjäna mer pengar på oetiska sätt” or ”tjänar pengar på oetiska sätt”.

## 10. [M] row 23613  error_label='M'
- span [39, 42): 'klä' -> 'klär'
- original : För det andra kräver samhället att man klä på sig olika kläder i olika situationer.
- corrected: För det andra kräver samhället att man klär på sig olika kläder i olika situationer.
- ok?      : not ok, ”har på sig” or ”klär sig i” instead of “klär på sig”, unless you mean the act of putting on clothes

## 11. [S] row 13400  error_label='S'
- span [7, 29): 'är inte nödvändigt att' -> 'behöver inte'
- original : Kläder är inte nödvändigt att vara dyra eller följa modet.
- corrected: Kläder behöver inte vara dyra eller följa modet.
- ok?      : ok

## 12. [S] row 30495  error_label='S'
- span [22, 22): '' -> 'och'
- original : Det finns en lekpark, gratis parkering utanför.
- corrected: Det finns en lekpark, och gratis parkering utanför.
- ok?      : okish, would probably have said “och det finns gratis parkering utanför” for clarity. Oh yeah and if you change it to that remove the comma.

## 13. [S] row 8540  error_label='S'
- span [108, 108): '' -> 'på'
- original : När jag precis hade börjat på gymnasiet träffade jag min första kärlek, och jag funderar på hur dum jag var den tiden.
- corrected: När jag precis hade börjat på gymnasiet träffade jag min första kärlek, och jag funderar på hur dum jag var på den tiden.
- ok?      : ok

## 14. [S] row 16911  error_label='S'
- span [46, 46): '' -> 'att'
- original : Jag hoppas att du kan få många nya vänner och vi kan ses snart.
- corrected: Jag hoppas att du kan få många nya vänner och att vi kan ses snart.
- ok?      : ok

## 15. [S] row 8543  error_label='S'
- span [76, 76): '' -> 'jag'
- original : När jag precis hade börjat på gymnasiet träffade jag min första kärlek, och funderar på hur dum jag var på den tiden.
- corrected: När jag precis hade börjat på gymnasiet träffade jag min första kärlek, och jag funderar på hur dum jag var på den tiden.
- ok?      : ok

## 16. [S] row 5990  error_label='S'
- span [24, 24): '' -> 'och'
- original : På rasten kan vi dricka prata med varandra… Jag tycker att min skola är jätteviktig för mig här i Sverige eftersom jag där lär mig svenska språket som jag kan använda i mitt liv här, och jag känner att många människor blir mina bästa vänner.
- corrected: På rasten kan vi dricka och prata med varandra… Jag tycker att min skola är jätteviktig för mig här i Sverige eftersom jag där lär mig svenska språket som jag kan använda i mitt liv här, och jag känner att många människor blir mina bästa vänner.
- ok?      : not ok, just remove the där from ”eftersom jag där lär mig svenska språket”. Also just ”svenska” is fine instead of “svenska språket”, but this also doesn’t look like it’s someone who is super fluent so the sentence over is a little clunky. Also why … in the beginning?

## 17. [S] row 15331  error_label='S'
- span [66, 66): '' -> 'som'
- original : Jag tycker att det svårt att ta ställning till exakt vilken ålder ska vara röstberättigande: 18 eller 16, eller varför inte 17?
- corrected: Jag tycker att det svårt att ta ställning till exakt vilken ålder som ska vara röstberättigande: 18 eller 16, eller varför inte 17?
- ok?      : ok

## 18. [S] row 32082  error_label='S'
- span [54, 54): '' -> 'inte'
- original : De var fattiga och tiggde pengar till mat eftersom de hade någonting och de åt insekter när de var hungriga.
- corrected: De var fattiga och tiggde pengar till mat eftersom de inte hade någonting och de åt insekter när de var hungriga.
- ok?      : ok

## 19. [S] row 8863  error_label='S'
- span [87, 87): '' -> 'sig'
- original : När den äldre brodern får reda på detta vänds hans värld upp och ned, och då söker han till den närmaste tryggheten han känner, hans tjej som ger familjen stöd och omsorg.
- corrected: När den äldre brodern får reda på detta vänds hans värld upp och ned, och då söker han sig till den närmaste tryggheten han känner, hans tjej som ger familjen stöd och omsorg.
- ok?      : ok

## 20. [S] row 18332  error_label='S'
- span [28, 28): '' -> 'sig'
- original : Innan han ska gå tittar han omkring igen för att vara säker på att han inte har missat någonting.
- corrected: Innan han ska gå tittar han sig omkring igen för att vara säker på att han inte har missat någonting.
- ok?      : ok

## 21. [O] row 5656  error_label='O'
- span [61, 65): 'sama' -> 'samma'
- original : Romanen ville att läsaren skulle tänka på andra som lever på sama jord men som är födda i ett land som inte har resurser eller där politikerna inte är så bra.
- corrected: Romanen ville att läsaren skulle tänka på andra som lever på samma jord men som är födda i ett land som inte har resurser eller där politikerna inte är så bra.
- ok?      : ok

## 22. [O] row 4440  error_label='O'
- span [0, 3): 'som' -> 'Som'
- original : som Anita Björkqvist skriver i sin text kom den första telefonen till Sverige ett år efter att den hade uppfunnits, och Stockholm blev den så kallat telefontätaste staden.
- corrected: Som Anita Björkqvist skriver i sin text kom den första telefonen till Sverige ett år efter att den hade uppfunnits, och Stockholm blev den så kallat telefontätaste staden.
- ok?      : not ok, ”så kallade” not ”så kallat”

## 23. [O] row 17095  error_label='O'
- span [30, 43): 'engelska kurs' -> 'engelskakurs'
- original : Jag har planerat att börja en engelska kurs därför att jag har hittat ett jobb men de sa att jag måste lära mig engelska.
- corrected: Jag har planerat att börja en engelskakurs därför att jag har hittat ett jobb men de sa att jag måste lära mig engelska.
- ok?      : ok

## 24. [O] row 24272  error_label='O'
- span [0, 6): 'Fickan' -> 'Flickan'
- original : Fickan försöker på magisk väg förändra sin mors inställning vilket leder till att hon istället förvandlas till en björn.
- corrected: Flickan försöker på magisk väg förändra sin mors inställning vilket leder till att hon istället förvandlas till en björn.
- ok?      : ok

## 25. [O] row 28606  error_label='O'
- span [0, 3): 'det' -> 'Det'
- original : det är bra om man går dit också.
- corrected: Det är bra om man går dit också.
- ok?      : ok

## 26. [O] row 5808  error_label='O'
- span [47, 51): 'hart' -> 'har'
- original : Redan i det gamla Grekland och genom historien hart skönlitteraturen också fungerat som något som vi har kunnat lära oss något av.
- corrected: Redan i det gamla Grekland och genom historien har skönlitteraturen också fungerat som något som vi har kunnat lära oss något av.
- ok?      : ok

## 27. [O] row 17809  error_label='O'
- span [26, 32): 'famijl' -> 'familj'
- original : Jag bor i Sverige med min famijl.
- corrected: Jag bor i Sverige med min familj.
- ok?      : ok

## 28. [O] row 22350  error_label='O'
- span [65, 72): 'exemple' -> 'exempel'
- original : Grekland är ett härligt land där man kan göra roliga saker, till exemple simma, gå på bar och besöka olika underbara platser.
- corrected: Grekland är ett härligt land där man kan göra roliga saker, till exempel simma, gå på bar och besöka olika underbara platser.
- ok?      : ok

## 29. [O] row 16643  error_label='O'
- span [34, 40): 'bratar' -> 'pratar'
- original : Jag kommer från B-hemland och jag bratar kurdiska och arabiska.
- corrected: Jag kommer från B-hemland och jag pratar kurdiska och arabiska.
- ok?      : ok

## 30. [O] row 31214  error_label='O'
- span [50, 55): 'påsen' -> 'pausen'
- original : Dessutom finns det många studenter på SFI, och på påsen är det lång kö till kaffeautomaten, så ibland kan vi inte dricka kaffe.
- corrected: Dessutom finns det många studenter på SFI, och på pausen är det lång kö till kaffeautomaten, så ibland kan vi inte dricka kaffe.
- ok?      : ok, but ”kaffemaskinen” instead of “kaffeautomaten” unless it’s supposed to be a vending machine with coffee

## 31. [L] row 11435  error_label='L'
- span [66, 77): 'på lång väg' -> 'långt'
- original : Men det är klart att bilen är det bästa alternativet för att resa på lång väg eller flytta till en annan stad.
- corrected: Men det är klart att bilen är det bästa alternativet för att resa långt eller flytta till en annan stad.
- ok?      : ok

## 32. [L] row 30868  error_label='L'
- span [186, 188): 'av' -> 'genom'
- original : Det andra verket, filmen "Frost", handlar om en självisolerad prinsessa som råkat förtrolla sin syster med sina magiska krafter vilket riskerar systerns liv om förtrollningen inte bryts av en äkta kärlek.
- corrected: Det andra verket, filmen "Frost", handlar om en självisolerad prinsessa som råkat förtrolla sin syster med sina magiska krafter vilket riskerar systerns liv om förtrollningen inte bryts genom en äkta kärlek.
- ok?      : not ok, use “av misstag”, ”råkade” or ”har råkat” instead of “råkat”.

## 33. [L] row 26960  error_label='L'
- span [0, 2): 'Då' -> 'Sedan'
- original : Då stod jag mer än två timmar vid valparna i skogen.
- corrected: Sedan stod jag mer än två timmar vid valparna i skogen.
- ok?      : ok? Both sentences could be correct depending on context.

## 34. [L] row 25189  error_label='L'
- span [86, 94): 'samtidet' -> 'samtidigt'
- original : En massa folk tittar på matchen och sjunger och stampar fötterna och klappar händerna samtidet.
- corrected: En massa folk tittar på matchen och sjunger och stampar fötterna och klappar händerna samtidigt.
- ok?      : ok

## 35. [L] row 29304  error_label='L'
- span [153, 156): 'man' -> 'det'
- original : Det som kan tas upp som livsläxa är att oavsett vilka situationer man hamnar i, oavsett hur illa det går med en människa man står så pass nära, så löser man sig ändå.
- corrected: Det som kan tas upp som livsläxa är att oavsett vilka situationer man hamnar i, oavsett hur illa det går med en människa man står så pass nära, så löser det sig ändå.
- ok?      : ok

## 36. [L] row 14727  error_label='L'
- span [4, 10): 'tänker' -> 'tycker'
- original : Jag tänker det verkar bättre som present till henne eftersom hon gillar den mycket.
- corrected: Jag tycker det verkar bättre som present till henne eftersom hon gillar den mycket.
- ok?      : ok

## 37. [L] row 3550  error_label='L'
- span [151, 155): 'lika' -> 'jämlika'
- original : T.ex. finns det många fattiga, och de känner sig orättvist behandlade och skamsna och de kan inte prata med de rika människorna för de känner sig inte lika med de rika.
- corrected: T.ex. finns det många fattiga, och de känner sig orättvist behandlade och skamsna och de kan inte prata med de rika människorna för de känner sig inte jämlika med de rika.
- ok?      : ok

## 38. [L] row 30537  error_label='L'
- span [14, 23): 'ställning' -> 'förutsättningar'
- original : Det finns bra ställning för undervisning i finlandssvenska i skolan både i tal och skrift, menar Riad i sin artikel där hon även citerar Torkel Janssons, professor i historia vid Uppsala universitet, åsikt: "Medelklassen inser numera nyttan med att vara tvåspråkig och sätter barnen i svenskspråkiga skolor.
- corrected: Det finns bra förutsättningar för undervisning i finlandssvenska i skolan både i tal och skrift, menar Riad i sin artikel där hon även citerar Torkel Janssons, professor i historia vid Uppsala universitet, åsikt: "Medelklassen inser numera nyttan med att vara tvåspråkig och sätter barnen i svenskspråkiga skolor.
- ok?      : ok

## 39. [L] row 895  error_label='L'
- span [38, 42): 'hela' -> 'alla'
- original : Vi tänker inte på hur det inverkar på hela detaljer i livet.
- corrected: Vi tänker inte på hur det inverkar på alla detaljer i livet.
- ok?      : ok

## 40. [L] row 5724  error_label='L'
- span [49, 52): 'tid' -> 'stund'
- original : Restaurangen har god mat och man kan ha en rolig tid där.
- corrected: Restaurangen har god mat och man kan ha en rolig stund där.
- ok?      : ok

## Summary (borderline 'okish' / 'ok?' counted as ok)

- M: 5/10 ok
- S: 9/10 ok
- O: 9/10 ok
- L: 9/10 ok
- Total: 32/40 ok
- Not ok: 3, 5, 6, 9, 10, 16, 22, 32
