# Edgebook

DevOps, Assignment 1. IE University. 4 October 2026.

This is a paper trading desk for prediction markets. A prediction market asks a yes or no question, and the price of yes is the crowd's chance that the answer is yes. A price of 0.65 means the crowd thinks it is 65% likely. I built an app that takes those markets, asks an outside model called Jev for its own chance, and compares the two. The gap between them is the edge. If the gap is big enough, and the model sounds sure enough, the app places a bet with fake money. When the market has already finished, the app scores the bet and also scores whether Jev was closer to the truth than the crowd was.

The point was never to send a real order. It was to see, honestly, if the model knew something the market did not. On the test I actually ran, it did not.

## Who it is for

I pictured a small student investing club. The people using it are analysts who want to look at a screen, see the model's chance next to the market's chance, and see a paper portfolio. They care that every guess is written down, that the score is fair, and that no real money moves. A few hundred markets is enough. One small database file handles that. There is no login, because the assignment did not ask for accounts, and a login would not make the forecasts any better.

## How I worked

I did not design the whole app on day one and then build it in a straight line. I wrote the plan first, on 28 September: what the app is, what it is not allowed to do, and a list of small commits in order. Then I built one slice at a time, from that day through 4 October, and pushed the work as I went.

Each slice had to work before the next one started. First the settings, so the app can start with nothing configured. Then the database. Then the split between the two halves of the app. Then loading markets, then news, then asking the model, then the betting rules, then settling, then the score, then the page you click. The last day was a check that a fresh copy of the project starts with no keys, and a decision about what I was not going to build.

That is an iterative way of working. The plan existed, but it was allowed to change when I learned something. The important change came at the end. After I saw the score, I wrote down that I would not add user accounts, a clock that runs the app by itself, or real orders. If I had frozen every decision before the experiment, I would have been tempted to keep adding features to hide a weak result. The result is the result.

## What I set out to do

I gave myself four goals, and I can check each one.

I wanted, by the deadline, to run the real model on the 35 practice markets that have already finished, once with no news and once with news, and to write down both scores. I did that. Neither run dropped a market.

I wanted those runs to place paper bets and to settle them, and to be able to say how much fake money was won or lost. Five bets were placed. Two won, three lost. The total is a loss of 50.04.

I wanted the tests to stay offline and to cover more than 70% of the code. They cover 97%, across 62 tests. A test never calls the real model, the market site, or the news site. It uses saved examples instead.

I wanted the app to start when no keys are set. It does. If you do not configure anything, it uses the bundled markets, the bundled headlines, and a stand-in decider that does not need the internet.

## The shape of the app

There is one program. It serves a page and a set of JSON routes. The page does not do the math. The buttons on the page ask the routes to do it, and then the page draws whatever comes back. That matters because the score you see is the same score the tests check. The page cannot quietly invent a nicer number.

The program is split in two. One half goes out and gathers. It loads markets, collects headlines, and asks for a probability. The other half decides. It looks at the probabilities it was given, chooses whether to bet, settles the bets, and scores them. The deciding half is not allowed to reach into the gathering half. The only things that pass between them are two plain records: an estimate, which is one forecast tied to one price, and a resolution, which is the final yes or no once a market has finished. One small piece of glue in the middle is allowed to see both halves, because somebody has to hand the estimate over and later hand the outcome back.

That split is there so the two halves could later become two separate services without a rewrite. For this assignment they still live in one process and share one database file.

Anything that changes data, the buttons that sync, fetch news, estimate, bet, and settle, can be locked with an optional admin token. If I never set the token, the lock is off and the buttons work. If I set it, the request has to send the same token. Looking at the page, the portfolio, and the score stays open either way. The health check stays open too.

The outside services are optional. The live market feed, the live news feed, and the real model are only used if I turn them on and provide a key. The keys come from the environment. They are not written in the code, not written in the database notes, and not printed in errors. With nothing set, the app never tries to call them.

## How the data is kept

There is one database file, and the app is only allowed to write inside one folder. That folder is what a later deployment would put on a disk that survives a restart.

A market is a question, its rules, a category, an end date, and, once it has finished, an outcome. The price is not stored on the market itself. It is stored as a snapshot: this price, at this time. An estimate points at the snapshot that was current when the model was asked. If I load markets again later, the new price is a new snapshot. The old one stays, so the edge is still the gap against the price the model actually saw, not against a price that arrived afterwards. That was a deliberate choice. Putting the price on the market row would have been simpler, and it would have been dishonest, because the next refresh would have overwritten the number the score depends on.

Headlines are stored per market, and the same article is not stored twice. When the model is asked, it only sees headlines that were published before the snapshot. A headline from after the price was taken is dropped. The outcome is never put in the note that goes to the model. The note is saved with the estimate, so I can later show exactly what the model was allowed to see. That is the protection against cheating by accident: on markets that have already finished, it is easy to leak the answer into the question.

Bets sit in their own table. A bet remembers which estimate it came from, but it does not use a hard link into the other half's tables. One bet per estimate. Pressing the button again does not double the stake.

## What a run actually does

First the app loads markets into the local database. In the default mode those markets come from a file of 35 questions that have already resolved, each with the price as it stood before the outcome was known.

Then it gathers headlines. In the default mode those also come from a file, and they are filtered so they are not from the future relative to that price.

Then it asks for a chance. It can ask with the question alone, or with the headlines attached. Those two settings are scored separately, so I can see whether the news helped. The second time I ask, markets that were already estimated are skipped, so I do not spend another call on the same question.

Then it looks at each forecast. It only bets when three things are true at once: the gap versus the market is wide enough, the model is confident enough, and there was enough information in what it was shown. If the model is below the market rather than above it, the bet is on no, not a skip. The stake is small at a small gap and capped so one bet cannot be huge. All of that uses fake money.

Then, for markets that have an outcome, it closes the open bets. A winning bet pays out like a share: you get the stake back plus the profit from buying the right side at that price. A losing bet loses the stake. The result is rounded to cents.

Last, it scores every forecast against what happened, not only the ones that became bets. The score is a Brier score. You take the chance the forecaster gave, subtract what actually happened, square that miss, and average the squares. A perfect run scores 0. Always saying 50% scores 0.25, every time, because the miss is always one half and half squared is a quarter. Lower is better. The same score is computed for the market prices, on the same markets, so the comparison is fair. A second view, calibration, groups the forecasts into buckets from 0 to 1. If the model says about 70%, the things in that bucket should happen about 70% of the time. A bucket where the forecast is 3% and reality is 20% means the model was much too sure that those things would not happen.

## What the real run showed

I turned the real model on, still using the 35 bundled markets, and ran it twice. Once with the question only. Once with the stored headlines. Both finished cleanly.

The market's Brier score was 0.136. Jev's was about 0.210 without news, and about 0.210 with news. The news changed Jev by less than a ten-thousandth. The market's score did not change at all, because the prices and the outcomes were the same 35 markets either way. Lower is better, so the crowd was closer to the truth than the model was.

The calibration explains the gap. Without news, 29 of the 35 forecasts sat in the lowest bucket, between 0 and 10%. The average forecast in that bucket was about 3%. The share that actually happened was about 21%. Jev was far too pessimistic on the longshots. It kept saying "almost no" about things that happened a fifth of the time. The market's low bucket was much tighter: it also predicted a very small chance, and the things in that bucket really did happen rarely.

The betting rule did what it was built to do. It placed five paper bets, skipped the rest, won two, lost three, and finished down 50.04. I am not going to loosen the rule now to get more bets on these same 35 markets. I have already seen how they ended. Betting the ones the rule refused, after the fact, would just be dressing up the backtest. Adding another news source is the same kind of mistake. The news I already had barely moved the score, and a new feed is another way for tomorrow's headline to leak into yesterday's forecast. Accounts, and a timer that presses the buttons for me, do not change the probability the model returns. They only add a login and a clock.

So the desk stays on paper. Real orders wait until some later batch of markets, markets I have not already peeked at, beats the market's score of 0.136. The next assignment is about deploying this app, not about making the model profitable.

## How to run it

You need Python 3.12. Create a virtual environment, install the pinned requirements, and start the app with `python app.py`. It listens on port 8000. Leave the token box on the page empty.

There is no settings file you have to create. If you want the live model or the live news, you export the key in the terminal before you start. If the key is missing, the app falls back to the offline stand-in and does not crash. The database folder can be pointed somewhere else. That is the only folder the app writes to.

## How I checked it

I cared most about the decisions that place a bet and the score that says whether the model beat the market. Those are plain calculations: numbers in, numbers out, no database and no network inside them. They are the parts I have to be able to explain, so they are the parts the tests lean on. The outside services are checked with saved replies, so a test does not need a key or a connection and cannot accidentally spend a request.

I also started a brand new copy of the project, installed it from scratch, and ran it with the keys unset. The health check came back fine, and the database file showed up only in the folder I had pointed it at. I searched the project for key material and did not find any. There is no Docker file and no pipeline file in the repo. Those belong to the deployment assignment, not this one.

## What I used AI for

I used Cursor and Claude Code while I built this. The record is a table in the project, one row for each real piece of work, from the first planning files through the page. For every row I wrote, in my own words, what that piece does. The tools drafted code and I accepted most of it. Where I changed something, the row says so. The decisions in the decision log are mine. The tool only cleaned up the wording after I had picked.

The limits I gave it were the same limits I had written down: no extra libraries beyond the small list, no live calls from the tests, no keys in the files, and no pretending a result is better than the run that produced it. The charts on the page use a chart library that is saved inside the project and loaded from there, so the page still works with the network off.

## What I am willing to say in one paragraph

Edgebook loads markets, asks a model for its own probability, bets with fake money only where the disagreement is large, and then scores that model against the crowd on markets that have already finished. On 35 markets the crowd won. Its score was 0.136 and the model's was about 0.210. News did not help. Five paper bets lost 50.04. I kept the app on paper, without accounts and without a scheduler, because those would not fix the forecast. The next step is to deploy what I have, and to wait for a new set of markets before I trust it with anything else.
